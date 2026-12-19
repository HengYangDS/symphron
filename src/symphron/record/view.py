"""The record body and the agent projection (record format 4, product form 3.1). The body is the
Markdown list the person and the agents keep; its readings are kept as versions in the readings
ledger; its quotes are checked against the words ledger; the projection puts what is the person's
on evidence apart from what is still to be confirmed, within a budget, and says what it shortened
or cut."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from .record import append, conventions, entries
from .state import (
    Reading,
    StateFault,
    collapse,
    compute,
    reading_entry,
    reading_key,
)


class BodyFault(Exception):
    """A record body states something its grammar does not know."""


@dataclass
class Item:
    id: str
    level: str
    state: str
    line: int
    fields: dict[str, str] = field(default_factory=dict)
    quotes: list[str] = field(default_factory=list)
    gloss: str | None = None
    reading: str | None = None
    serves: list[str] = field(default_factory=list)
    limited_by: list[str] = field(default_factory=list)


@dataclass
class Projection:
    text: str
    shortened: int
    cut: int
    exceeded: bool


def parse_body(text: str) -> list[Item]:
    rules = conventions()["body"]
    heading, quote, gloss = (
        re.compile(rules["heading"]),
        re.compile(rules["quote"]),
        re.compile(rules["gloss"]),
    )
    grammar = (rules["words_label"], rules["reading_label"], rules["relations_label"])
    names = "|".join(map(re.escape, grammar))
    # A grammar field: `- Label: value`, or in bold, `- **Label** — value`, where the bold label
    # may carry a qualifier in parentheses and the value may follow a colon instead of the dash.
    labelled = re.compile(
        rf"^- (?:({names}):|\*\*({names})(?:\s*[（(][^）)]*[）)])?\*\*\s*[—:：])\s*(.*)$"
    )
    bold_grammar = re.compile(rf"^- \*\*({names})\b")  # a bold grammar label, in any form
    item_line = re.compile(rf"^\s{{0,3}}{re.escape(rules['item_prefix'].rstrip())}(\s|$)")
    items: list[Item] = []
    ids: set[str] = set()
    current: Item | None = None
    opened: str | None = None  # the field an indented line continues
    fenced = False
    for number, line in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)
        if stripped.startswith(("```", "~~~")):
            fenced, opened = not fenced, None
            continue
        if fenced:
            continue
        if item_line.match(line):
            opened = None
            found = heading.match(stripped)
            if (
                not found
                or found["level"] not in rules["levels"]
                or found["state"] not in rules["states"]
            ):
                raise BodyFault(
                    f"line {number} is an item heading the body grammar does not know: {line!r}"
                )
            if found["id"] in ids:
                raise BodyFault(f"line {number} repeats the identifier {found['id']}")
            ids.add(found["id"])
            current = Item(found["id"], found["level"], found["state"], number)
            items.append(current)
        elif indent < 4 and stripped.startswith(rules["section_prefix"]):
            current, opened = None, None
        elif (
            current is not None and indent > 0 and stripped.startswith("- ") and opened is not None
        ):
            # an indented list under an open field continues that field's value, as text
            current.fields[opened] = f"{current.fields[opened].rstrip()} {stripped.strip()}".strip()
        elif current is not None and indent < 4 and stripped.startswith("- "):
            found = labelled.match(stripped)
            if found:
                label, value = found.group(1) or found.group(2), found.group(3)
            elif bold_grammar.match(stripped):
                raise BodyFault(
                    f"line {number} writes a field the body grammar does not know: {line!r}"
                )
            elif ": " in stripped:
                label, value = stripped[2:].split(": ", 1)
                label = label.split(" (")[0].split(" of ")[0]
            else:
                opened = None
                continue
            if label in grammar and label in current.fields:
                raise BodyFault(f"line {number} gives {label} a second time for {current.id}")
            if label == rules["reading_label"] and not value.strip():
                raise BodyFault(f"line {number} gives {current.id} an empty reading")
            current.fields.setdefault(label, value.rstrip())
            opened = label if label in grammar else None
        elif current is not None and opened is not None and line.strip():
            # a field's value continued on the next line, as a wrapped sentence is
            # (kept as written, so a stored reading keeps its hash; comparisons collapse both sides)
            current.fields[opened] = f"{current.fields[opened].rstrip()} {stripped.strip()}".strip()
        else:
            opened = None
    for item in items:
        words = item.fields.get(rules["words_label"], "")
        item.quotes = quote.findall(words)
        found = gloss.search(words)
        item.gloss = (
            found.group(1)
            if found and "「" not in found.group(1) and "」" not in found.group(1)
            else None
        )
        item.reading = item.fields.get(rules["reading_label"])
        relations = item.fields.get(rules["relations_label"], "")
        item.serves = [
            i
            for group in re.findall(rules["serves"], relations)
            for i in re.findall(rules["item_id"], group)
        ]
        item.limited_by = [
            i
            for group in re.findall(rules["limited_by"], relations)
            for i in re.findall(rules["item_id"], group)
        ]
    return items


def body_defects(items: list[Item], body: Path) -> list[str]:
    """The items in force that cannot be acted on: one line per item that lacks a field its level
    requires, or whose Plan names no file or does not name it. An empty value is missing; one that
    starts with `none` counts as present. A Plan's first word that does not end in `.md` names no
    file, and a file that cannot be read or decoded names nothing."""
    rules = conventions()["body"]
    required = rules.get("required", {})
    plan = rules.get("plan_label")
    root = body.resolve().parent
    for candidate in (root, *root.parents):
        if (candidate / ".git").exists():
            root = candidate
            break
    found: list[str] = []
    for item in items:
        if item.state not in rules["projected_states"]:
            continue
        for label in required.get(item.level, ()):
            value = item.fields.get(label)
            if value is None or not value.strip():
                found.append(f"{item.id} ({item.level}) lacks {label}")
            elif label != plan or value.strip().lower().startswith("none"):
                continue
            else:
                first = value.split()[0]
                if not first.endswith(".md"):
                    found.append(f"{item.id} ({item.level}) Plan {value[:30]} names no .md file")
                    continue
                try:
                    text = (root / first).read_text(encoding="utf-8")
                except OSError, UnicodeError:
                    text = ""
                if not re.search(
                    r"(?<![0-9A-Za-z_-])" + re.escape(item.id) + r"(?![0-9A-Za-z_-])", text
                ):
                    found.append(f"{item.id} ({item.level}) Plan {first} does not name it")
    return found


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sync_readings(items: list[Item], readings_path: Path, *, now: str | None = None) -> int:
    """Store each item's reading as the next version when its text differs from the latest stored
    one. The versions are numbered under the ledger's lock, so two projections at once store a
    new text once."""
    stamp = now or _now()

    def next_versions(stored_entries: list[dict]) -> list[dict]:
        latest: dict[str, dict] = {}
        for entry in stored_entries:
            if not (
                isinstance(entry.get("entry"), str)
                and isinstance(entry.get("version"), int)
                and isinstance(entry.get("sha256"), str)
            ):
                raise StateFault(
                    f"a readings entry lacks its entry, version or hash: {sorted(entry)}"
                )
            if entry["entry"] not in latest or entry["version"] > latest[entry["entry"]]["version"]:
                latest[entry["entry"]] = entry
        new = []
        for item in items:
            stored = latest.get(item.id)
            if item.reading and (
                stored is None
                or stored["sha256"] != hashlib.sha256(item.reading.encode("utf-8")).hexdigest()
            ):
                new.append(
                    reading_entry(
                        Reading(
                            item.id, (stored["version"] + 1) if stored else 1, item.reading, stamp
                        )
                    )
                )
        return new

    added, _ = append(readings_path, prepare=next_versions, key=reading_key)
    return added


def verify_quotes(
    items: list[Item], words_path: Path, *, words: Iterable[dict] | None = None
) -> dict[tuple[str, str], tuple[str, str | None] | None]:
    """For each (item, quote): where it was said, as the record id and, for one answer of a form
    (which shares its record with the other answers), its question; found in a stored message of
    the person's own words or a control reply that holds the quote verbatim, whitespace runs
    collapsed. None when found nowhere. `words`, when given, are the entries already read from
    `words_path`."""
    said = []
    for w in entries(words_path) if words is None else words:
        if w.get("source") not in ("own", "control"):
            continue
        if not (isinstance(w.get("text"), str) and isinstance(w.get("message_id"), str)):
            raise StateFault(
                f"a words entry of the person's own words lacks its text or record: {sorted(w)}"
            )
        said.append((collapse(w["text"]), (w["message_id"], w.get("question"))))
    result = {}
    for item in items:
        for quote in item.quotes:
            wanted = collapse(quote)
            result[(item.id, quote)] = next(
                (record for text, record in said if wanted and wanted in text), None
            )
    return result


def _excerpt(quotes: list[str], limit: int) -> str:
    text = "」「".join(quotes)
    return "「" + (text if len(text) <= limit else text[: limit - 3] + "[…]") + "」"


def _sentence(text: str, limit: int) -> str:
    """The first sentence; a cut, at the sentence end or at the limit, is marked."""
    stripped = text.strip()
    end = re.search(r"。+[」』）)\]】》〉”’\"']*|(?<=\.)\s+", stripped)
    cut = None
    if end is not None:
        cut = end.start() if end.group(0)[0].isspace() else end.end()
    first = stripped if cut is None else stripped[:cut]
    more = cut is not None and bool(stripped[cut:].strip())
    if len(first) > limit:
        first = first[: limit - 3] + "[…]"
    return first + " […]" if more and not first.endswith("[…]") else first


def project(
    body_path: Path,
    words_path: Path,
    questions_path: Path,
    readings_path: Path,
    *,
    budget: int | None = None,
    now: str | None = None,
    words: Iterable[dict] | None = None,
    name: str | None = None,
    ledgers: Path | None = None,
) -> Projection:
    rules = conventions()["projection"]
    nameable = re.compile(conventions()["body"]["item_id"])
    budget = budget if budget is not None else rules["budget"]
    try:
        text = body_path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise BodyFault(f"{body_path} is not UTF-8 text ({error})") from None
    items = parse_body(text)
    sync_readings(items, readings_path, now=now)
    rows = list(entries(words_path) if words is None else words)
    verified = verify_quotes(items, words_path, words=rows)
    states = compute(words_path, questions_path, readings_path, words=rows)
    latest = {}
    for key, state in states.items():
        if key[0] not in latest or key[1] > latest[key[0]].version:
            latest[key[0]] = state

    shown = [i for i in items if i.state in conventions()["body"]["projected_states"]]
    keep_rank = {level: rank for rank, level in enumerate(rules["keep_order"])}
    show_rank = {level: rank for rank, level in enumerate(rules["show_order"])}
    by_keep = sorted(shown, key=lambda i: (keep_rank.get(i.level, len(keep_rank)), i.line))

    def lines_for(item: Item, with_reading: bool) -> tuple[list[str], list[str]]:
        basis, to_confirm = [], []
        good = [q for q in item.quotes if verified[(item.id, q)]]
        bad = [q for q in item.quotes if not verified[(item.id, q)]]
        links = (f" ↑{', '.join(item.serves)}" if item.serves else "") + (
            f" ⊘{', '.join(item.limited_by)}" if item.limited_by else ""
        )
        gloss = f" ({item.gloss})" if item.gloss else ""
        state = latest.get(item.id)
        reading_shown = bool(
            with_reading
            and item.reading
            and state is not None
            and state.sha256 == hashlib.sha256(item.reading.encode("utf-8")).hexdigest()
        )
        if good:
            basis.append(
                f"- {item.id} {item.level}: {_excerpt(good, rules['quote_limit'])}{gloss}{links}"
            )
        if bad:
            to_confirm.append(
                f"- {item.id} {item.level}, words unverified: "
                f"{_excerpt(bad, rules['quote_limit'])}{gloss}{links if not good else ''}"
            )
        if reading_shown and state.state == "confirmed":
            basis.append(
                f"- {item.id} reading (confirmed): "
                f"{_sentence(item.reading, rules['reading_limit'])}"
            )
        elif reading_shown and state.state not in ("corrected", "void"):
            # an identifier outside the marker's form can never be restated, so never confirmed
            status = (
                state.state
                if nameable.fullmatch(item.id)
                else f"cannot be confirmed: no marker names {item.id}"
            )
            to_confirm.append(
                f"- {item.id} reading ({status}): {_sentence(item.reading, rules['reading_limit'])}"
            )
        if not item.quotes and not (reading_shown and state.state not in ("corrected", "void")):
            # nothing else would show this item, so say that its words are missing
            to_confirm.append(f"- {item.id} {item.level}: no words recorded; read the body{links}")
        return basis, to_confirm

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]

    def header(count: int, shortened: int, cut: int, exceeded: bool) -> str:
        return (
            f"Record {body_path} (sha {digest}); {count} items, {shortened} shortened, "
            f"{cut} cut{', over budget' if exceeded else ''}. Basis is the person's verified words "
            "and confirmed readings; act on it. To confirm: act only in ways that can be undone. "
            "Read the body for anything shortened or cut."
        )

    weights: dict[tuple[str, bool], int] = {}
    for item in by_keep:
        for with_reading in (True, False):
            basis, to_confirm = lines_for(item, with_reading)
            weights[(item.id, with_reading)] = sum(len(line) + 1 for line in basis + to_confirm)

    def size(count: int, lines: int, shortened: int, cut: int) -> int:
        # render joins its fixed lines and the items with one newline, so each item line costs its
        # length plus one; the frame is measured each time because its digits change with the fit
        frame = "\n".join(
            [
                header(count, shortened, cut, False),
                rules["precedence"],
                "## Basis",
                "## To confirm",
            ]
        )
        return len(frame) + lines

    def render(
        kept: list[Item], no_reading: set[str], shortened: int, cut: int, exceeded: bool
    ) -> str:
        basis, to_confirm = [], []
        for item in sorted(kept, key=lambda i: (show_rank.get(i.level, len(show_rank)), i.line)):
            b, t = lines_for(item, item.id not in no_reading)
            basis += b
            to_confirm += t
        return "\n".join(
            [
                header(len(kept), shortened, cut, exceeded),
                rules["precedence"],
                "## Basis",
                *basis,
                "## To confirm",
                *to_confirm,
            ]
        )

    def with_destinations(output: str, exceeded: bool) -> str:
        if ledgers is None or name is None or exceeded:
            return output
        from . import destinations

        room = budget - len(output)
        for compact in (False, True):
            lines = destinations.section(ledgers, name, compact=compact, words=rows)
            if lines and sum(len(line) + 1 for line in lines) <= room:
                parts = output.split("\n")
                return "\n".join([*parts[:2], *lines, *parts[2:]])
        return output

    kept, no_reading = list(by_keep), set()
    full = render(kept, no_reading, 0, 0, False)
    if len(full) <= budget:
        return Projection(with_destinations(full, False), 0, 0, False)
    total = sum(weights[(item.id, True)] for item in by_keep)
    shortened = 0
    # Shorten first, from the last item of the keep order, and only items whose reading line is
    # shown; then cut, from the lowest class first. The header names what the output lost.
    for item in reversed(by_keep):
        if (
            item.reading
            and item.quotes
            and item.id not in no_reading
            and weights[(item.id, False)] < weights[(item.id, True)]
        ):
            no_reading.add(item.id)
            shortened += 1
            total -= weights[(item.id, True)] - weights[(item.id, False)]
            if size(len(kept), total, shortened, 0) <= budget:
                break
    cut, remaining, cut_ids = 0, len(kept), set()
    for item in reversed(by_keep):
        if size(remaining, total, shortened, cut) <= budget:
            break
        if item.level not in rules["never_cut"]:
            cut_ids.add(item.id)
            remaining -= 1
            total -= weights[(item.id, item.id not in no_reading)]
            cut += 1
    kept = [item for item in kept if item.id not in cut_ids]
    shortened = len([i for i in kept if i.id in no_reading])
    output = render(kept, no_reading, shortened, cut, False)
    exceeded = len(output) > budget
    if exceeded:
        output = render(kept, no_reading, shortened, cut, True)
    return Projection(with_destinations(output, exceeded), shortened, cut, exceeded)
