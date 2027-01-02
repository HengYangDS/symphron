"""The agreement state of each version of a reading, computed only from three
ledgers: the person's words, the question log, and the readings. Nothing here is stored as state;
a state side file would only be a cache of `compute`'s result. Any entry the computation cannot
read safely stops it with StateFault; nothing is guessed."""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .record import append, conventions, entries, form_controls
from .redact import redacted_matches
from .rows import (
    QUESTION_ROW,
    WORDS_ROW,
    Row,
    StateFault,
    check_row,
    checked_rows,
    is_words,
    text_hash,
)

if TYPE_CHECKING:
    from .ledgers import Ledgers


@dataclass(frozen=True)
class Reading:
    entry: str
    version: int
    text: str
    written_at: str
    quotes: tuple[str, ...] = ()
    action: str | None = None  # a hard-to-undo action this version authorizes, if any


@dataclass
class State:
    entry: str
    version: int
    sha256: str
    # not restated | awaiting answer | not contradicted | confirmed | corrected | void
    state: str = "not restated"
    evidence: dict = field(default_factory=dict)
    approval: str | None = None  # None (no action) | "not granted" | "granted"
    approval_evidence: dict = field(default_factory=dict)
    to_verify: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Unresolved:
    """A restatement whose text fits the latest reading of two or more entries; it binds none."""

    message_id: str
    text: str
    entries: tuple[str, ...]


class States(dict[tuple[str, int], State]):
    """The agreement state of every stored version, with the restatements no one version can
    claim."""

    def __init__(self, *args, unresolved: Iterable[Unresolved] = (), **kwargs):
        super().__init__(*args, **kwargs)
        self.unresolved: tuple[Unresolved, ...] = tuple(unresolved)


# Han characters, kana, bopomofo and CJK punctuation: scripts written without spaces between
# words. Hangul is left out, because Korean writes spaces; so are fullwidth Latin letters and
# digits.
_CJK = (
    "\u2e80-\u312f"  # radicals, CJK symbols and punctuation, kana, bopomofo
    "\u3190-\u4dbf"  # kanbun to Han extension A
    "\u4e00-\u9fff\uf900-\ufaff"  # Han, Han compatibility
    "\ufe10-\ufe1f\ufe30-\ufe4f"  # vertical and compatibility forms
    "\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65"  # fullwidth punctuation
    "\U00020000-\U0003134f"  # Han extensions B onwards
)
_WRAP_BETWEEN_CJK = re.compile(rf"(?<=[{_CJK}])\s+(?=[{_CJK}])")
_SENTENCE_END = re.compile(r"[\s。.！!，,；;：:]+$")


def collapse(text: str) -> str:
    """The text with a whitespace run between two CJK characters removed and every other run as one
    space, so a wrapped line holds what it held unwrapped. The quote check and the restatement match
    compare both sides through it; stored texts are kept as written."""
    return re.sub(r"\s+", " ", _WRAP_BETWEEN_CJK.sub("", text)).strip()


def restatement_body(text: str, phrases: Iterable[str]) -> str:
    """A restatement's body: its text without one leading restatement phrase and the colon after
    it, with whitespace runs collapsed."""
    body = text.lstrip()
    for phrase in phrases:
        if body.casefold().startswith(phrase.casefold()):
            body = body[len(phrase) :].lstrip()
            break
    if body.startswith((":", "：")):
        body = body[1:].lstrip()
    return collapse(body)


def answer_text(text: str) -> str:
    """An answer as it is matched against the lists: collapsed, without trailing sentence
    punctuation, with letter case folded."""
    return _SENTENCE_END.sub("", collapse(text)).casefold()


def is_reading_row(row: object) -> bool:
    """Whether a stored ledger row is a reading row: one of kind `reading`. A row of another kind
    is kept beside the readings; a row with no kind is malformed and refused."""
    return isinstance(row, dict) and row.get("kind") == "reading"


def reading_key(entry: dict) -> tuple | None:
    if not is_reading_row(entry):
        return None
    return ("reading", entry["entry"], entry["version"])


def _reading_quotes(row: dict, where: str, fault: type[Exception]) -> None:
    quotes = row.get("quotes", [])
    if not (isinstance(quotes, list) and all(isinstance(q, str) and q for q in quotes)):
        raise fault(f"{where} has quotes that are not a list of records")


READING_ROW = Row(
    "reading",
    required={"kind": str},
    identifier="entry",
    version="version",
    text="text",
    time="written_at",
    optional_text=("action",),
    check=_reading_quotes,
    non_blank=True,
)


def _checked_reading(row: dict, where: str) -> datetime:
    """The time of one stored version of a reading, after the checks the store and the computation
    share: an identifier as a heading holds it, a positive version, a text with its hash, a time
    with a zone, a list of quoted records, and an action only as a text."""
    return check_row(row, where, READING_ROW, StateFault)


def reading_entry(reading: Reading) -> dict:
    """The ledger entry of one version of a reading; refused when the computation would refuse
    it."""
    text = reading.text if isinstance(reading.text, str) else None
    entry = {
        "kind": "reading",
        "entry": reading.entry,
        "version": reading.version,
        "text": reading.text,
        "sha256": text_hash(text) if text is not None else None,
        "written_at": reading.written_at,
        "quotes": list(reading.quotes),
        **({"action": reading.action} if reading.action is not None else {}),
    }
    _checked_reading(entry, f"reading {reading.entry!r} v{reading.version!r}")
    return entry


def store_readings(path: Path, readings: Iterable[Reading]) -> tuple[int, int]:
    """Store each version of a reading once; a stored version never changes. Every version is
    checked before any is written."""
    return append(path, [reading_entry(reading) for reading in readings], key=reading_key)


def _by_place(
    rows: list[dict],
) -> tuple[dict[tuple, list[dict]], dict[tuple, list[datetime]]]:
    """Rows, already in time order, grouped by (agent, session), with their times beside them."""
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(row["agent"], row["session"])].append(row)
    return grouped, {place: [row["_at"] for row in group] for place, group in grouped.items()}


def compute(ledgers: Ledgers, *, words: Iterable[dict] | None = None, live=None) -> States:
    rules = conventions()
    agreement = rules["agreement"]
    marker, approval_marker = (
        re.compile(rules["marker"]),
        re.compile(rules["approval_marker"]),
    )
    confirm, reject, no_change, approve = (
        {answer_text(text) for text in agreement[name]}
        for name in (
            "confirm_answers",
            "reject_answers",
            "no_change_answers",
            "approve_answers",
        )
    )
    form_pairs, form_agents = form_controls()
    live = live if live is not None else ledgers.live()
    words = sorted(
        checked_rows(
            [row for row in live.rows("words", words) if is_words(row)],
            WORDS_ROW,
            StateFault,
        ),
        key=lambda w: w["_at"],
    )
    shown = sorted(
        checked_rows(live.rows("questions"), QUESTION_ROW, StateFault),
        key=lambda s: (s["_at"], s["position"]),
    )
    readings = []
    stored: set[tuple[str, int]] = set()
    for number, row in enumerate(entries(ledgers.readings), start=1):
        if not is_reading_row(row) and row.get("kind") is not None:
            continue
        where = f"readings entry {number} ({row.get('entry')!r} v{row.get('version')!r})"
        at = _checked_reading(row, where)
        if (row["entry"], row["version"]) in stored:
            raise StateFault(f"{where} is stored a second time; a stored version never changes")
        stored.add((row["entry"], row["version"]))
        readings.append(row | {"_at": at})

    def number(m: re.Match) -> int:
        try:
            return int(m["version"])
        except ValueError:
            raise StateFault(
                f"the marker {m.group(0)!r} names a version that is not a number"
            ) from None

    def named(text: str) -> set[tuple[str, int]]:
        """The versions of readings a text names, apart from approval markers."""
        return {(m["entry"], number(m)) for m in marker.finditer(approval_marker.sub("", text))}

    def approvals(text: str) -> set[tuple[str, int]]:
        return {(m["entry"], number(m)) for m in approval_marker.finditer(text)}

    for item in shown:
        found = named(item["text"]) | approvals(item["text"])
        if (
            "entry" in item
            and "version" in item
            and found
            and (item["entry"], item["version"]) not in found
        ):
            raise StateFault(
                f"question-log entry {item['message_id']!r} names {sorted(found)} in its text "
                f"but {item['entry']} v{item.get('version')} in its fields"
            )
    texts = {(r["entry"], r["version"]): collapse(r["text"]) for r in readings}
    states = {
        (r["entry"], r["version"]): State(
            r["entry"],
            r["version"],
            r["sha256"],
            approval="not granted" if r.get("action") else None,
        )
        for r in readings
    }
    written = {(r["entry"], r["version"]): r["_at"] for r in readings}
    versions: dict[str, list[dict]] = defaultdict(list)
    for r in readings:
        versions[r["entry"]].append(r)
    for rows in versions.values():
        rows.sort(key=lambda r: r["version"])

    def latest_before(entry: str, at: datetime) -> dict | None:
        found = None
        for r in versions.get(entry, ()):
            if r["_at"] < at:
                found = r
        return found

    # An unmarked restatement binds by its text to the one entry whose latest reading version
    # written before it has that text; a text that fits two or more entries binds none.
    phrases = rules["restatement_phrases"]
    text_bound: dict[int, tuple[str, int] | None] = {}
    unresolved: list[Unresolved] = []
    for item in shown:
        if item["kind"] != "restatement" or "entry" in item or "version" in item:
            continue
        body = restatement_body(item["text"], phrases)
        fits: list[tuple[str, int]] = []
        if body:
            for entry in sorted(versions):
                r = latest_before(entry, item["_at"])
                if r is not None and texts[(entry, r["version"])] == body:
                    fits.append((entry, r["version"]))
        if len(fits) == 1:
            text_bound[id(item)] = fits[0]
        else:
            text_bound[id(item)] = None
            if len(fits) > 1:
                unresolved.append(
                    Unresolved(item["message_id"], item["text"], tuple(e for e, _ in fits))
                )
    words_in, _ = _by_place(words)
    shown_in, shown_times = _by_place(shown)
    person_times = {
        place: [w["_at"] for w in group if w["source"] in ("own", "control")]
        for place, group in words_in.items()
    }
    own_times = {
        place: [w["_at"] for w in group if w["source"] == "own" and "control" not in w]
        for place, group in words_in.items()
    }
    asked: dict[tuple, list[dict]] = defaultdict(list)
    for item in shown:
        if item["kind"] == "question":
            asked[(item["agent"], item["session"], item.get("control"))].append(item)

    def asks(shown_text: str, answer_text: str) -> bool:
        """Whether an answer names the question shown: the two stores may have redacted different
        secrets of the same text, so in either text each mark stands for any text."""
        return redacted_matches(shown_text, answer_text) or redacted_matches(
            answer_text, shown_text
        )

    def bound(item: dict) -> tuple[str, int] | None:
        """The version a shown item names, if it exists and was written strictly before it was
        shown; a marked restatement binds by its marker only when its text holds that version's
        text, and an unmarked restatement binds by its text."""
        if "entry" not in item or "version" not in item:
            return text_bound.get(id(item)) if item.get("kind") == "restatement" else None
        key = (item["entry"], item["version"])
        if key not in states or written[key] >= item["_at"]:
            return None
        if item.get("kind") == "restatement" and texts[key] not in collapse(item["text"]):
            return None
        return key

    def turn_of(answer: dict) -> list[dict]:
        """What the agent showed in the answer's session after the person's previous message and
        before this answer; only the person's own and control messages bound a turn."""
        place = (answer["agent"], answer["session"])
        times, at = person_times.get(place, []), answer["_at"]
        before = bisect_left(times, at)
        since = shown_times.get(place, [])
        start = bisect_right(since, times[before - 1]) if before else 0
        return shown_in[place][start : bisect_left(since, at)] if since else []

    latest: dict[tuple[str, int], dict] = {}
    latest_restatement: dict[tuple[str, int], dict] = {}
    for item in shown:
        key = bound(item)
        place = (item["_at"], item.get("position", 0))
        if key is not None and (
            key not in latest or place > (latest[key]["_at"], latest[key].get("position", 0))
        ):
            latest[key] = item
            if item["kind"] == "restatement":
                latest_restatement[key] = item
    for key, item in latest.items():
        states[key].state = "awaiting answer"
        states[key].evidence = {
            "shown": item["message_id"],
            "shown_at": item["timestamp"],
        }

    # Every answer that binds a version is a candidate; the latest decides (see below).
    candidates: dict[tuple[str, int], list[tuple[datetime, str, dict, str]]] = defaultdict(list)
    approval_candidates: dict[tuple[str, int], list[tuple[datetime, str, dict, str]]] = defaultdict(
        list
    )

    def report(keys: Iterable[tuple[str, int] | None], answer: dict) -> None:
        for key in sorted({key for key in keys if key is not None}):
            states[key].to_verify.append(answer["message_id"])

    # Control answers, bound through the question they name.
    for answer in words:
        if answer["source"] != "control":
            continue
        if not (isinstance(answer.get("control"), str) and answer["control"]):
            raise StateFault(
                f"words entry {answer['message_id']!r} is a control reply without its control"
            )
        if not isinstance(answer.get("question"), str):
            # an empty question is a known shape (buttons offered without an ask); it binds nothing
            raise StateFault(
                f"words entry {answer['message_id']!r} is a control reply without its question"
            )
        found = [
            s
            for s in asked.get((answer["agent"], answer["session"], answer["control"]), [])
            if s["_at"] < answer["_at"] and asks(s["text"], answer["question"])
        ]
        if answer.get("asked_in"):
            found = [s for s in found if s.get("call_id") == answer["asked_in"]]
        if len(found) != 1:
            report(map(bound, found), answer)
            continue
        question = found[0]
        # One label of a choice control is doubtful beside a question asked in prose in the same
        # reply; a form records the question each answer belongs to, so it needs no such guard.
        choice = (answer["agent"], answer["control"]) not in form_pairs and (
            answer["agent"] not in form_agents
        )
        if choice and any(s["kind"] == "question" and "control" not in s for s in turn_of(answer)):
            report(map(bound, turn_of(answer)), answer)
            continue
        approvals = {(m["entry"], number(m)) for m in approval_marker.finditer(question["text"])}
        if approvals:
            key = next(iter(approvals))
            if (
                len(approvals) == 1
                and not named(question["text"]) - approvals
                and key in states
                and states[key].approval
                and written[key] < question["_at"]
            ):
                approval_candidates[key].append(
                    (
                        answer["_at"],
                        "granted" if answer_text(answer["text"]) in approve else "not granted",
                        {
                            "answer": (answer["message_id"], answer["sha256"]),
                            "question": question["message_id"],
                        },
                        f"{answer['message_id']} ({answer['question']!r})",
                    )
                )
            continue
        versions = named(question["text"])
        if len(versions) > 1:
            # A question about two versions asks about neither alone.
            report((key for key in versions if key in states), answer)
            continue
        key, text = bound(question), answer_text(answer["text"])
        if key is None or text in no_change:
            continue
        candidates[key].append(
            (
                answer["_at"],
                "confirmed" if text in confirm else "void" if text in reject else "corrected",
                {
                    "answer": (answer["message_id"], answer["sha256"]),
                    "question": question["message_id"],
                    "reading": states[key].sha256,
                    "how": "control",
                },
                f"{answer['message_id']} ({answer['question']!r})",
            )
        )

    # A typed rejection as the person's first message after a version's latest restatement blocks
    # the promotion of its version from awaiting an answer to not contradicted.
    typed_rejections: set[tuple[str, int]] = set()

    # Typed confirmation: the person's own words; what the agent showed since the person's previous
    # message restated exactly one version, every restatement in it named a stored version, and
    # nothing else was asked.
    for answer in words:
        if answer["source"] != "own" or "control" in answer:
            continue
        text = answer_text(answer["text"])
        if text not in confirm and text not in reject:
            continue
        place, at = (answer["agent"], answer["session"]), answer["_at"]
        times = person_times.get(place, [])
        if bisect_right(times, at) - bisect_left(times, at) > 1:
            continue  # another message at the same moment: which came first cannot be shown
        turn = turn_of(answer)
        restated = [s for s in turn if s["kind"] == "restatement"]
        if not restated:
            continue
        keys = {bound(s) for s in restated}
        if text in reject:
            # only block each version when this is the first own message after its *latest*
            # restatement, and a turn may restate several versions
            for key in keys - {None}:
                latest_one = latest_restatement.get(key)
                if latest_one is not None and any(
                    bound(s) == key
                    and (latest_one["message_id"], latest_one.get("position"))
                    == (s["message_id"], s.get("position"))
                    for s in restated
                ):
                    typed_rejections.add(key)
            continue
        if None in keys or len(keys) != 1:
            continue
        key = next(iter(keys))
        if any(s["kind"] == "question" for s in turn):
            continue
        candidates[key].append(
            (
                at,
                "confirmed",
                {
                    "answer": (answer["message_id"], answer["sha256"]),
                    "question": restated[-1]["message_id"],
                    "reading": states[key].sha256,
                    "how": "typed",
                },
                answer["message_id"],
            )
        )

    # The latest answer to a version decides, through whichever channel it came; answers at the
    # same latest moment that disagree cannot be ordered, so the computation stops.
    for key, found in candidates.items():
        last = max(at for at, *_ in found)
        final = [c for c in found if c[0] == last]
        if len({state for _, state, _, _ in final}) > 1:
            raise StateFault(
                f"{key[0]} v{key[1]} has answers at one moment that disagree: "
                + ", ".join(sorted(record for *_, record in final))
            )
        states[key].state, states[key].evidence = final[-1][1], final[-1][2]

    # The latest answer to an approval question decides; answers at the same latest moment that
    # disagree stop the computation like any other answer.
    for key, found in approval_candidates.items():
        last = max(at for at, *_ in found)
        final = [c for c in found if c[0] == last]
        if len({state for _, state, _, _ in final}) > 1:
            raise StateFault(
                f"{key[0]} v{key[1]} has approval answers at one moment that disagree: "
                + ", ".join(sorted(record for *_, record in final))
            )
        states[key].approval, states[key].approval_evidence = final[-1][1], final[-1][2]

    # A version that is void or corrected authorizes nothing, whatever an earlier answer granted.
    for state in states.values():
        if state.state in ("void", "corrected") and state.approval is not None:
            state.approval = "not granted"
            state.approval_evidence = {}

    # Restated long ago and never answered: not contradicted, unless an answer waits to be
    # verified or the first message after the restatement rejected it.
    for key, state in states.items():
        if state.state == "awaiting answer" and not state.to_verify and key not in typed_rejections:
            item = latest[key]
            times = own_times.get((item["agent"], item["session"]), [])
            if len(times) - bisect_right(times, item["_at"]) >= agreement["not_contradicted_after"]:
                state.state = "not contradicted"
    return States(states, unresolved=unresolved)
