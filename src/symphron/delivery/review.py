"""The person reviews the judge's proposals in the terminal. Before the cards are shown, a
message whose latest answer is an abstention for a reason the conventions list as passing is
judged again with the review's longer time limit; each answer is appended to `reviews.jsonl`
beside the ledgers as it is given. Symphron never edits the record body: an accepted card names
the level and reading the agent is to write."""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from symphron import reading

from ..extraction import conventions
from ..record import BodyFault, RewrittenWords, append, collapse, entries, parse_body
from ..record.registry import STAMP
from .judge import answer_entry, judge_message, message_from_word, rejudge_key

_DIGITS = re.compile(r"(\d*)(e?)", flags=re.IGNORECASE)
_HELP = (
    "Not understood: Enter accepts, a number chooses a level, e rewrites the reading, "
    "r rejects, s skips, q quits."
)
_ACTIONS = {"q": "quit", "s": "skip", "r": "reject"}


def message_identity(entry: dict) -> tuple:
    """What names one message of the person across the proposals and reviews ledgers."""
    index = (entry["index"],) if "index" in entry else ()
    return (
        entry.get("agent"),
        entry.get("session"),
        entry.get("message_id"),
        entry.get("time"),
        entry.get("question"),
        *index,
    )


def review_key(entry: dict) -> tuple:
    """One verdict per message; the ledger refuses a second, different verdict for it."""
    return ("review", *message_identity(entry))


def latest_answers(path: Path) -> dict[tuple, dict]:
    """For each message, its latest answer: a review's `rejudge` entry over the hook's proposal,
    or the proposal when the hook's answer is the only one. In the order messages first appear."""
    latest: dict[tuple, dict] = {}
    if path.exists():
        for entry in entries(path):
            latest[message_identity(entry)] = entry
    return latest


def reviewed(path: Path) -> dict[tuple, dict]:
    """The verdicts stored, by message identity."""
    if not path.exists():
        return {}
    return {message_identity(entry): entry for entry in entries(path)}


def words_by_identity(path: Path, *, words: Iterable[dict] | None = None) -> dict[tuple, dict]:
    """The stored words entries, by message identity as the proposals and reviews name it: the
    question kept as stored, since a control that is not a form stores it without the nulling
    the words ledger applies to its own keys. `words`, when given, are the entries already read
    from `path`."""
    if words is None:
        words = entries(path) if path.exists() else ()
    found: dict[tuple, dict] = {}
    for word in words:
        identity = (
            word.get("agent"),
            word.get("session"),
            word.get("message_id"),
            word.get("timestamp"),
            word.get("question"),
            *((word["index"],) if "index" in word else ()),
        )
        found[identity] = word
    return found


def _retryable(answer: dict) -> bool:
    reason = answer.get("abstain_reason")
    kind = answer.get("kind")
    if kind != "ambiguous" or not isinstance(reason, str):
        return False
    return any(reason.startswith(prefix) for prefix in conventions()["judge"]["retry_reasons"])


def _transcripts(ledgers: Path) -> dict[str, Path]:
    """Each session's record that a cursor beside the ledgers names, by session id."""
    folder, found = ledgers / "cursors", {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        try:
            file = Path(reading.loads(path.read_text(encoding="utf-8"))["path"])
        except OSError, ValueError, KeyError, TypeError:
            continue
        found.setdefault(file.stem, file)
    return found


def _outcome(answer: dict) -> str:
    if answer.get("kind") == "ambiguous":
        return f"abstain: {answer.get('abstain_reason') or 'no reason given'}"
    reading_text = answer.get("reading")
    return f"{answer.get('kind')}" + (f" — {reading_text}" if reading_text else "")


def rejudge(record: dict, home: Path, now: str) -> int:
    """Judge again each unreviewed message whose latest answer is an abstention for a retryable
    reason, with the conventions' review time limit, and append each answer as a `rejudge` entry.
    Returns how many messages were judged."""
    ledgers = record["ledgers"]
    proposals = ledgers / "proposals.jsonl"
    latest = latest_answers(proposals)
    if not latest:
        return 0
    done = reviewed(ledgers / "reviews.jsonl")
    todo = [
        identity
        for identity, entry in latest.items()
        if identity not in done and _retryable(entry.get("answer") or {})
    ]
    if not todo:
        return 0
    limit = float(conventions()["judge"]["review_timeout_seconds"])
    words, transcripts = words_by_identity(ledgers / "words.jsonl"), _transcripts(ledgers)
    count = f"{len(todo)} message" + ("" if len(todo) == 1 else "s")
    print(f"[{record['name']}] judging again {count} (limit {limit:g} s):")
    judged = 0
    for identity in todo:
        entry = latest[identity]
        word = words.get(identity)
        message = message_from_word(word) if word is not None else None
        if message is None:
            print("  skipped: the stored words cannot name the message")
            continue
        transcript = transcripts.get(entry.get("session"))
        try:
            answer = judge_message(
                home, record, entry.get("session"), message, transcript, limit=limit
            )
        except KeyboardInterrupt:
            print("  interrupted; the remaining messages stay for the next review")
            break
        if answer is None:
            print("  no judge is configured; the remaining messages stay for the next review")
            break
        fresh = answer_entry("rejudge", record, message, now, answer)
        append(proposals, [fresh], key=rejudge_key)
        judged += 1
        print(f"  {_outcome(answer)}")
    return judged


def _parse(answer: str, levels: list[str]) -> tuple[str, tuple[str | None, bool] | None] | None:
    """A line as (action, payload): accept, quit, skip, reject, or change with the chosen level or
    None and whether a new reading follows. None when the line is not an answer."""
    text = answer.strip()
    if text == "":
        return "accept", None
    if text.lower() in _ACTIONS:
        return _ACTIONS[text.lower()], None
    match = _DIGITS.fullmatch(text)
    if match is None or not (match.group(1) or match.group(2)):
        return None
    number, edit = match.group(1), match.group(2)
    level = None
    if number:
        index = int(number)
        if not 1 <= index <= len(levels):
            return None
        level = levels[index - 1]
    return "change", (level, bool(edit))


def _read(prompt: str) -> str | None:
    """One line from the person; None when the input ends, the terminal is closed or the person
    interrupts with Ctrl-C, all of which end the review as quitting does."""
    try:
        return input(prompt)
    except EOFError, KeyboardInterrupt, RuntimeError:
        print()
        return None


def _show(card: dict, levels: list[str]) -> None:
    answer = card["answer"]
    reading_text = answer.get("reading")
    numbered = "  ".join(f"{rank} {level}" for rank, level in enumerate(levels, 1))
    print(f"[{card['record']}] {card['text']!r}")
    print(f"  proposed: {card['kind']}" + (f" — {reading_text}" if reading_text else ""))
    if answer.get("evidence_span"):
        print(f"  evidence: {answer['evidence_span']}")
    print(f"  levels: {numbered}")
    print(
        "  Enter accepts · a number changes the level · e rewrites the reading · "
        "r rejects · s skips · q quits"
    )


def _ask(card: dict, levels: list[str]) -> str:
    """Show one card and store its verdict. Returns the action taken."""
    kind, proposed = card["kind"], card["answer"].get("reading")
    started = time.monotonic()
    _show(card, levels)
    parsed = None
    while parsed is None:
        line = _read("> ")
        if line is None:
            return "quit"
        parsed = _parse(line, levels)
        if parsed is None:
            print(f"  {_HELP}")
    action, payload = parsed
    if action in ("quit", "skip"):
        if action == "skip":
            print("  skipped; the card stays for the next review")
        return action
    level, reading_text = kind, proposed
    if action == "change":
        chosen, edit = payload
        if chosen is not None:
            level = chosen
        if edit:
            line = _read("reading> ")
            if line is None:
                return "quit"
            if line.strip():
                reading_text = line.strip()
    seconds = round(time.monotonic() - started, 1)
    rejected = action == "reject"
    entry = {
        "kind": "review",
        "record": card["record"],
        "agent": card["entry"]["agent"],
        "session": card["entry"]["session"],
        "message_id": card["entry"]["message_id"],
        "time": card["entry"]["time"],
        **({"question": card["entry"]["question"]} if card["entry"].get("question") else {}),
        **({"index": card["entry"]["index"]} if "index" in card["entry"] else {}),
        "sha256": card["entry"].get("sha256"),
        "at": card["at"],
        "verdict": "rejected" if rejected else "accepted",
        "level": None if rejected else level,
        "reading": None if rejected else reading_text,
        "proposed": {"kind": kind, "reading": proposed},
        "level_changed": not rejected and level != kind,
        "reading_changed": not rejected and reading_text != proposed,
        "seconds": seconds,
    }
    try:
        append(card["path"], [entry], key=review_key)
    except RewrittenWords:
        print("  this message has a different verdict stored; left as stored")
        return "refused"
    print(f"  rejected ({seconds} s)" if rejected else f"  accepted: {level} ({seconds} s)")
    return action


def _cards(record: dict, stamp: str, levels: list[str]) -> tuple[list[dict], int]:
    """Each unreviewed card of one record, the latest message first, and how many answers wait
    without becoming a card: an abstention, or a level with no reading to accept."""
    ledgers = record["ledgers"]
    latest = latest_answers(ledgers / "proposals.jsonl")
    done = reviewed(ledgers / "reviews.jsonl")
    words = words_by_identity(ledgers / "words.jsonl")
    cards, waiting = [], 0
    for identity, entry in latest.items():
        if identity in done:
            continue
        answer = entry.get("answer") or {}
        kind = answer.get("kind")
        if kind == "ambiguous":
            waiting += 1
            continue
        if kind not in levels:
            continue
        reading_text = answer.get("reading")
        if not isinstance(reading_text, str) or not reading_text.strip():
            waiting += 1
            continue
        cards.append(
            {
                "record": record["name"],
                "entry": entry,
                "text": words.get(identity, {}).get("text", ""),
                "answer": answer,
                "kind": kind,
                "at": stamp,
                "path": ledgers / "reviews.jsonl",
            }
        )
    cards.reverse()  # the latest message first
    return cards, waiting


def review(home: Path, declared: list[dict], *, now: str | None = None) -> int:
    """Judge again what the hook could not answer in time, then show each unreviewed card of the
    declared records, newest first, and store each verdict. One quit ends the whole review; the
    cards of the records after it stay for the next one. Returns 0."""
    stamp = now or datetime.now(UTC).strftime(STAMP)
    levels = list(conventions()["body"]["levels"])
    stored = left = waiting = 0
    stopped = False
    for record in declared:
        if not stopped:
            rejudge(record, home, stamp)
        cards, unshown = _cards(record, stamp, levels)
        waiting += unshown
        if stopped:
            left += len(cards)
            continue
        for rank, card in enumerate(cards):
            action = _ask(card, levels)
            if action == "quit":
                left += len(cards) - rank
                stopped = True
                break
            if action == "skip":
                left += 1
                continue
            if action == "refused":
                continue
            stored += 1
    if stored or left:
        print(f"{stored} verdict(s) stored; {left} card(s) left for the next review.")
    elif not waiting:
        print("No card is waiting.")
    if waiting:
        print(f"waiting: {waiting} abstention(s) not shown")
    return 0


def accepted_cards(record: dict, *, words: Iterable[dict] | None = None) -> list[dict]:
    """Each accepted card of one record, in the order the verdicts were stored, with the message
    text, the level and reading the person kept and what the judge proposed."""
    ledgers = record["ledgers"]
    by_identity = words_by_identity(ledgers / "words.jsonl", words=words)
    return [
        {
            "text": by_identity.get(identity, {}).get("text", ""),
            "level": verdict.get("level"),
            "reading": verdict.get("reading"),
            "proposed": verdict.get("proposed") or {},
        }
        for identity, verdict in reviewed(ledgers / "reviews.jsonl").items()
        if verdict.get("verdict") == "accepted"
    ]


def body_quotes(record: dict) -> list[str]:
    """The quotes of every item of the record's body, collapsed as quotes are compared; a body
    that cannot be read is a BodyFault."""
    try:
        text = record["body"].read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BodyFault(f"{record['body']} cannot be read ({error})") from None
    return [
        collapse(quote) for item in parse_body(text) for quote in item.quotes if collapse(quote)
    ]


def accepted_waiting(record: dict, *, words: Iterable[dict] | None = None) -> list[dict]:
    """The accepted cards whose message no item of the body quotes, with the level and reading to
    write. A quote counts for a card when it occurs in that card's message and in no other accepted
    message; when that message is part of another accepted message or repeated, no quote can be
    unique to it, so any quote in it counts. A card whose message is not stored stays waiting."""
    quotes = body_quotes(record)
    cards = accepted_cards(record, words=words)
    said = [collapse(card["text"]) for card in cards]
    waiting = []
    for index, card in enumerate(cards):
        text = said[index]
        others = [other for rank, other in enumerate(said) if rank != index]
        shared = any(text in other for other in others)
        written = bool(text) and any(
            quote in text and (shared or all(quote not in other for other in others))
            for quote in quotes
        )
        if not written:
            waiting.append(card)
    return waiting


def waiting_line(count: int) -> str:
    """The projection's one line naming the accepted cards the body does not yet hold."""
    if count <= 0:
        return ""
    noun = "card" if count == 1 else "cards"
    return (
        f"{count} accepted {noun} not yet in the body; "
        "`symphron proposals --accepted` lists them to write."
    )


def _percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%" if whole else "0%"


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def measures(declared: list[dict]) -> list[str]:
    """The review measures over the declared records, as printed lines; the cards and abstentions
    still waiting are counted too, so the first review still has its numbers."""
    levels = set(conventions()["body"]["levels"])
    accepted = rejected = level_changed = reading_changed = 0
    seconds: list[float] = []
    waiting_cards = waiting_abstentions = 0
    for record in declared:
        ledgers = record["ledgers"]
        verdicts = reviewed(ledgers / "reviews.jsonl")
        for verdict in verdicts.values():
            if verdict.get("verdict") == "accepted":
                accepted += 1
                level_changed += 1 if verdict.get("level_changed") else 0
                reading_changed += 1 if verdict.get("reading_changed") else 0
            elif verdict.get("verdict") == "rejected":
                rejected += 1
            if isinstance(verdict.get("seconds"), int | float):
                seconds.append(float(verdict["seconds"]))
        for identity, entry in latest_answers(ledgers / "proposals.jsonl").items():
            if identity in verdicts:
                continue
            kind = (entry.get("answer") or {}).get("kind")
            if kind == "ambiguous":
                waiting_abstentions += 1
            elif kind in levels:
                waiting_cards += 1
    lines = [
        f"accepted: {accepted}",
        f"rejected: {rejected}",
        f"level changed: {level_changed} of {accepted} ({_percent(level_changed, accepted)})",
        f"reading changed: {reading_changed} of {accepted} ({_percent(reading_changed, accepted)})",
    ]
    if seconds:
        mean = sum(seconds) / len(seconds)
        lines.append(
            f"seconds per card: median {_median(seconds):.1f}, mean {mean:.1f} ({len(seconds)})"
        )
    else:
        lines.append("seconds per card: none stored")
    cards_noun = "card" if waiting_cards == 1 else "cards"
    lines.append(f"waiting: {waiting_cards} {cards_noun}, {waiting_abstentions} abstentions")
    return lines
