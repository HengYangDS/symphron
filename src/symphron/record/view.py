"""The record body and the agent projection (record format 4, product form 3.1). The body is the
Markdown list the person and the agents keep; its readings are kept as versions in the readings
ledger; its quotes are checked against the words ledger; the projection puts what is the person's
on evidence apart from what is still to be confirmed, within a budget, and says what it shortened
or cut."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .items import latest_texts, load, repository_root, require_ledger
from .items import render as render_items
from .record import conventions, entries
from .state import State, StateFault, collapse, compute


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
    not_selected: int = 0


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


def body_defects(items: list[Item], body: Path, *, check_plan: bool = True) -> list[str]:
    """The items in force that cannot be acted on: one line per item that lacks a field its level
    requires, or whose Plan names no file or does not name it. An empty value is missing; one that
    starts with `none` counts as present. A Plan's first word that does not end in `.md` names no
    file, and a file that cannot be read or decoded names nothing."""
    rules = conventions()["body"]
    required = rules.get("required", {})
    plan = rules.get("plan_label")
    root = repository_root(body)
    found: list[str] = []
    for item in items:
        if item.state not in rules["projected_states"]:
            continue
        for label in required.get(item.level, ()):
            value = item.fields.get(label)
            if value is None or not value.strip():
                found.append(f"{item.id} ({item.level}) lacks {label}")
            elif label != plan or not check_plan or value.strip().lower().startswith("none"):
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
                    r"(?<![0-9A-Za-z_-])" + re.escape(item.id) + r"(?![0-9A-Za-z_-])",
                    text,
                ):
                    found.append(f"{item.id} ({item.level}) Plan {first} does not name it")
    return found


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


def _prompt_paths(prompt: str, cwd: str | Path | None) -> list[Path]:
    """The paths named in the prompt: tokens holding `/` and no `://`, with surrounding punctuation
    dropped, a relative one resolved against the session's directory (skipped without one)."""
    from .config import real

    opening = "\"'`“‘([{<「『（【《*—–"
    closing = "\"'`”’)]}>.,;:!?。，、；：！？）】》」』*—–"
    paths: list[Path] = []
    for raw in prompt.split():
        token = raw.lstrip(opening).rstrip(closing)
        if "/" not in token or "://" in token:
            continue
        path = Path(token)
        if not path.is_absolute():
            if cwd is None:
                continue
            path = Path(cwd) / path
        resolved = real(str(path))
        # the filesystem root covers every absolute path, so it is never a named path
        if resolved == resolved.parent:
            continue
        paths.append(resolved)
    return paths


def _covers(pattern: Path, path: Path) -> bool:
    return path == pattern or pattern in path.parents


def _selects(
    applies: list[str] | None, anchor: Path, cwd: Path | None, prompt_paths: list[Path]
) -> bool:
    if not applies:
        return True
    from .config import real

    patterns = [
        real(pattern) if Path(pattern).is_absolute() else real(str(anchor / pattern))
        for pattern in applies
    ]
    if cwd is not None and any(_covers(pattern, cwd) for pattern in patterns):
        return True
    return any(
        _covers(pattern, path) or _covers(path, pattern)
        for pattern in patterns
        for path in prompt_paths
    )


@dataclass
class RecordRead:
    """A record as one delivery reads it: the items that apply where the session works, and what
    their quotes and readings rest on."""

    text: str
    rows: list[dict]
    loaded: dict[str, dict]
    in_force: list[Item]
    shown: list[Item]
    verified: dict[tuple[str, str], object]  # where a quote was found, or None
    latest: dict[str, State]

    def line(self, item: Item, with_reading: bool = True, *, level: bool = False) -> str:
        """The item's one line: the person's words, those not found marked, then the reading."""
        rules = conventions()["projection"]
        found = [q for q in item.quotes if self.verified[(item.id, q)]]
        others = [q for q in item.quotes if not self.verified[(item.id, q)]]
        said = [_excerpt(found, rules["quote_limit"])] if found else []
        if others:
            said.append(f"unverified {_excerpt(others, rules['quote_limit'])}")
        state = self.latest.get(item.id)
        if (
            with_reading
            and item.reading
            and state is not None
            and state.sha256 == hashlib.sha256(item.reading.encode("utf-8")).hexdigest()
            and state.state not in ("corrected", "void")
        ):
            named = "" if state.state == rules["usual_state"] else f"({state.state}) "
            said.append(f"→ {named}{_sentence(item.reading, rules['reading_limit'])}")
        limits = [ident for ident in item.limited_by if any(i.id == ident for i in self.shown)]
        return " ".join(
            [
                f"- {item.id} ({item.level})" if level else f"- {item.id}",
                *(said or ["no words recorded"]),
                *([f"(limited by {', '.join(limits)})"] if limits else []),
            ]
        )


def read_record(
    body_path: Path,
    words_path: Path,
    questions_path: Path,
    readings_path: Path,
    *,
    words: Iterable[dict] | None = None,
    cwd: str | Path | None = None,
    prompt: str | None = None,
) -> RecordRead:
    from .config import real

    ledgers_dir = readings_path.parent
    require_ledger(ledgers_dir)
    loaded = load(ledgers_dir)
    text = render_items(loaded, latest_texts(ledgers_dir))
    items = parse_body(text)
    rows = list(entries(words_path) if words is None else words)
    latest: dict[str, State] = {}
    for key, state in compute(words_path, questions_path, readings_path, words=rows).items():
        if key[0] not in latest or key[1] > latest[key[0]].version:
            latest[key[0]] = state

    anchor = real(str(repository_root(body_path)))
    cwd_path = real(str(cwd)) if cwd is not None else None
    prompt_paths = _prompt_paths(prompt, cwd) if prompt else []
    scoped = cwd is not None or bool(prompt and prompt.strip())

    def applies_here(ident: str) -> bool:
        return not scoped or _selects(loaded[ident].get("applies"), anchor, cwd_path, prompt_paths)

    in_force = [i for i in items if i.state in conventions()["body"]["projected_states"]]
    return RecordRead(
        text=text,
        rows=rows,
        loaded=loaded,
        in_force=in_force,
        shown=[item for item in in_force if applies_here(item.id)],
        verified=verify_quotes(items, words_path, words=rows),
        latest=latest,
    )


def project(
    body_path: Path,
    words_path: Path,
    questions_path: Path,
    readings_path: Path,
    *,
    budget: int | None = None,
    words: Iterable[dict] | None = None,
    name: str | None = None,
    cwd: str | Path | None = None,
    prompt: str | None = None,
    record: RecordRead | None = None,
) -> Projection:
    """The items that apply, one line each under their level, within the budget: first readings of
    items whose words tell are given up, then items, both from the last level and the oldest."""
    rules = conventions()["projection"]
    budget = budget if budget is not None else rules["budget"]
    if record is None:
        record = read_record(
            body_path,
            words_path,
            questions_path,
            readings_path,
            words=words,
            cwd=cwd,
            prompt=prompt,
        )
    order = rules["keep_order"]
    # the newest item of a level is kept longest: the later of two words prevails
    keep = sorted(record.shown, key=lambda i: (order.index(i.level), -i.line))
    lines = {item.id: record.line(item) for item in keep}
    held = Counter(item.level for item in keep)
    bare: set[str] = set()
    cut: set[str] = set()

    def header(exceeded: bool = False) -> str:
        count = len(keep) - len(cut)
        first = f"Record {name or body_path}: {count} item{'' if count == 1 else 's'}"
        if bare:
            first += f", {len(bare)} without {'its' if len(bare) == 1 else 'their'} reading"
        if cut:
            first += f", {len(cut)} left out"
        first += ", over budget" if exceeded else ""
        if bare or cut:
            first += f"; one in full: `symphron item show --record {name or 'NAME'} --id ID`"
        first += "."
        elsewhere = len(record.in_force) - len(record.shown)
        if elsewhere:
            first += (
                f" {elsewhere} more appl{'ies' if elsewhere == 1 else 'y'} elsewhere: "
                f"`symphron item list --record {name or 'NAME'}`."
            )
        return "\n".join([first, rules["legend"], rules["precedence"]])

    def heading(level: str) -> str:
        return f"## {level.capitalize()}s"

    # each item line costs its length plus one line feed; the header is measured each time,
    # because its counts change with the fit
    total = sum(len(line) + 1 for line in lines.values())

    def size() -> int:
        return len(header()) + total + sum(len(heading(x)) + 1 for x, n in held.items() if n)

    for item in reversed(keep):
        if size() <= budget:
            break
        short = record.line(item, False)
        tells = sum(map(len, item.quotes)) >= rules["telling_words"]
        if tells and len(short) < len(lines[item.id]):
            total -= len(lines[item.id]) - len(short)
            lines[item.id] = short
            bare.add(item.id)
    for item in reversed(keep):
        if size() <= budget:
            break
        if item.level not in rules["never_cut"]:
            total -= len(lines[item.id]) + 1
            held[item.level] -= 1
            bare.discard(item.id)
            cut.add(item.id)
    exceeded = size() > budget
    text = [header(exceeded)]
    for level in order:
        here = sorted((i for i in keep if i.level == level and i.id not in cut), key=_line)
        text += [heading(level), *(lines[item.id] for item in here)] if here else []
    return Projection(
        "\n".join(text), len(bare), len(cut), exceeded, len(record.in_force) - len(record.shown)
    )


def _line(item: Item) -> int:
    return item.line
