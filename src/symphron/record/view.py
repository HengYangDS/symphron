"""The record body (record format 4) and the projection of it for an agent. The body is written from
the items ledger; its readings are versions in the readings ledger, and its quotes are checked
against the words ledger. The projection says each item once, keeps the person's words apart from
an agent's reading, stays within a budget and counts what it gave up."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Container, Iterable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from .items import BodyFault, latest_texts, load, repository_root, require_ledger
from .paths import local_minute, real
from .record import conventions
from .rows import moment, text_hash
from .state import State, StateFault, collapse

if TYPE_CHECKING:
    from .ledgers import Ledgers


@dataclass
class Item:
    id: str
    level: str
    state: str
    line: int
    fields: dict[str, str] = field(default_factory=dict)
    quotes: list[str] = field(default_factory=list)
    reading: str | None = None
    serves: list[str] = field(default_factory=list)
    limited_by: list[str] = field(default_factory=list)


# a state that a reading claims for itself at its beginning
CLAIMS = re.compile(
    r"\A(?:\s*[(（](?:confirmed|awaiting answer|not contradicted|deferred)[)）])+\s*", re.IGNORECASE
)


@dataclass
class Projection:
    text: str
    shortened: int
    cut: int
    exceeded: bool
    not_selected: int = 0
    shown: frozenset[str] = frozenset()


def _grammar(rules: dict) -> tuple[re.Pattern, re.Pattern]:
    """The field line's patterns: a grammar field (`- Label: value`, or in bold,
    `- **Label** — value`, where the bold label may carry a qualifier in parentheses and the value
    may follow a colon instead of the dash), and a bold grammar label in any form."""
    grammar = (rules["words_label"], rules["reading_label"], rules["relations_label"])
    names = "|".join(map(re.escape, grammar))
    labelled = re.compile(
        rf"^- +(?:({names}):|\*\*({names})(?:\s*[（(][^）)]*[）)])?\*\*\s*[—:：])\s*(.*)$"
    )
    bold_grammar = re.compile(rf"^- +\*\*({names})\b")
    return labelled, bold_grammar


def _cut_label(label: str) -> str:
    """A plain field label as the grammar reads it: only up to a parenthetical or ` of `."""
    return re.split(r"\s*[（(]", label)[0].split(" of ")[0].strip()


# Markdown lines that start a block of their own; a field's value does not continue into them
BLOCK_START = re.compile(r"^(?:#{1,6}(?:\s|$)|>|\||(?:[-*_][ \t]*){3,}$|```|~~~)")


def label_reads_back(label: str) -> bool:
    """Whether the body grammar reads a plain field written with this label back as the same
    label."""
    if "*" in label or "\x00" in label or not label.strip():
        return False
    rules = conventions()["body"]
    labelled, bold_grammar = _grammar(rules)
    line = f"- {label}: probe"
    found = labelled.match(line)
    if found:
        read = found.group(1) or found.group(2)
    elif bold_grammar.match(line):
        return False
    elif (colon := re.match(r"^- ([^:：]+)[:：](.*)$", line)) is not None:
        read = _cut_label(colon.group(1))
    else:
        return False
    return read == label


def parse_body(text: str) -> list[Item]:
    rules = conventions()["body"]
    heading = re.compile(rules["heading"])
    labelled, bold_grammar = _grammar(rules)
    bold_any = re.compile(r"^- +\*\*([^*]+?)\*\*\s*[—:：]\s*(.*)$")
    item_line = re.compile(rf"^\s{{0,3}}{re.escape(rules['item_prefix'].rstrip())}(?!#)")
    items: list[Item] = []
    ids: set[str] = set()
    current: Item | None = None
    opened: str | None = None  # the field an indented line continues
    fence: str | None = None  # the marker that opened a fenced block
    for number, line in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)
        if fence is not None:
            closed = re.match(r"^ {0,3}(`{3,}|~{3,})[ \t]*$", line)
            if closed and closed.group(1)[0] == fence[0] and len(closed.group(1)) >= len(fence):
                fence, opened = None, None
            continue
        if opener := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
            fence, opened = opener.group(1), None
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
        elif current is not None and indent < 4 and stripped.startswith("- "):
            found = labelled.match(stripped)
            plain = found is None and not bold_grammar.match(stripped)
            if indent > 0 and opened is not None and plain:
                # an indented list under an open field continues that field's value, as text
                current.fields[opened] = (
                    f"{current.fields[opened].rstrip()} {stripped.strip()}".strip()
                )
                continue
            if found:
                label, value = found.group(1) or found.group(2), found.group(3)
            elif bold_grammar.match(stripped):
                raise BodyFault(
                    f"line {number} writes a field the body grammar does not know: {line!r}"
                )
            elif bold_any.match(stripped):
                bold_fields = bold_any.match(stripped)
                label = _cut_label(re.split(r"[（(]", bold_fields.group(1))[0].strip())
                value = bold_fields.group(2)
                if not label_reads_back(label):
                    raise BodyFault(f"line {number} cannot read back the label {label!r}")
            else:
                colon = re.match(r"^- ([^:：]*)[:：](.*)$", stripped)
                if colon is None:
                    opened = None
                    continue
                label = _cut_label(colon.group(1))
                value = colon.group(2).lstrip()
            if not label:
                raise BodyFault(f"line {number} has a field without a label: {line!r}")
            if "\x00" in label or "\x00" in value:
                raise BodyFault(f"line {number} has a NUL byte in a field")
            if label in current.fields:
                raise BodyFault(f"line {number} gives {label} a second time for {current.id}")
            if label == rules["reading_label"] and not value.strip():
                raise BodyFault(f"line {number} gives {current.id} an empty reading")
            current.fields[label] = value.rstrip()
            opened = label
        elif current is not None and opened is not None and line.strip():
            # a field's value continued on the next line, as a wrapped sentence is
            # (kept as written, so a stored reading keeps its hash; comparisons collapse both sides)
            if BLOCK_START.match(stripped):
                opened = None
                continue
            current.fields[opened] = f"{current.fields[opened].rstrip()} {stripped.strip()}".strip()
        else:
            opened = None
    for item in items:
        _annotate(item, rules)
    return items


def _annotate(item: Item, rules: dict) -> None:
    """The quote and relation lists and the reading a body's fields imply, read from the fields
    the same way whether they came from the body or from the items ledger."""
    quote = re.compile(rules["quote"])
    item.quotes = quote.findall(item.fields.get(rules["words_label"], ""))
    item.reading = item.fields.get(rules["reading_label"])
    relations = item.fields.get(rules["relations_label"], "")
    item.serves = [
        found
        for group in re.findall(rules["serves"], relations)
        for found in re.findall(rules["item_id"], group)
    ]
    item.limited_by = [
        found
        for group in re.findall(rules["limited_by"], relations)
        for found in re.findall(rules["item_id"], group)
    ]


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
        value = item.fields.get(plan) if plan and check_plan else None
        if value is None or not value.strip() or value.strip().lower().startswith("none"):
            continue
        first = value.split()[0]
        if first.startswith("/") or "\x00" in first or not first.endswith(".md"):
            found.append(f"{item.id} ({item.level}) Plan {value[:30]} names no .md file")
            continue
        try:
            text = (root / first).read_text(encoding="utf-8")
        except ValueError, OSError, UnicodeError:
            text = ""
        if not re.search(rf"(?<![0-9A-Za-z_-]){re.escape(item.id)}(?![0-9A-Za-z_-])", text):
            found.append(f"{item.id} ({item.level}) Plan {first} does not name it")
    return found


def verify_quotes(
    items: list[Item], ledgers: Ledgers, *, words: Iterable[dict] | None = None, live=None
) -> dict[tuple[str, str], tuple[str, str | None] | None]:
    """For each (item, quote): where it was said, as the record id and, for one answer of a form
    (which shares its record with the other answers), its question; found in a stored message of
    the person's own words or a control reply that holds the quote verbatim, whitespace runs
    collapsed. None when found nowhere. `words`, when given, are the entries already read from
    the words ledger."""
    live = live if live is not None else ledgers.live()
    said = []
    for w in live.rows("words", words):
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
    cut = text if len(text) <= limit else text[: limit - 3]
    trimmed = cut[:-1] if cut is not text and cut.endswith(("「", "」")) else cut
    return "「" + trimmed + ("[…]" if cut is not text else "") + "」"


def _sentence(text: str, limit: int) -> str:
    """The first sentence; a cut, at the sentence end or at the limit, is marked."""
    stripped = text.strip()
    end = re.search(
        r"""[。！？!?]+[」』）)\]】》〉”’"']*|\.[」』）)\]】》〉”’"']*(?=\s+[A-Z0-9「『（("'])""",
        stripped,
    )
    cut = end.end() if end is not None else None
    first = stripped if cut is None else stripped[:cut]
    more = cut is not None and bool(stripped[cut:].strip())
    room = limit - (4 if more else 3)
    if len(first) + (4 if more else 0) > limit:
        first = first[: max(room, 0)] + "[…]"
        more = False
    return first + " […]" if more else first


def _prompt_paths(prompt: str, cwd: str | Path | None) -> list[Path]:
    """The paths named in the prompt: tokens holding `/` and no `://`, with surrounding punctuation
    and a trailing line and column number dropped, a relative one resolved against the session's
    directory (skipped without one). One above the session's directory is not named: it holds every
    place beside it and tells none."""
    above = real(str(cwd)).parents if cwd is not None else ()
    opening = "\"'`“‘([{<「『（【《*—–"
    closing = "\"'`”’)]}>.,;:!?。，、；：！？）】》」』*—–…"
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in dict.fromkeys(re.split(r"[\s,;，；、]+", prompt)):
        if not raw:
            continue
        if (at := raw.rfind("](")) >= 0:
            raw = raw[at + 2 :]
        token = raw.lstrip(opening)
        while token and token[-1] in closing:
            keep = token.endswith("..") and not token.endswith("...")
            if keep and (len(token) == 2 or token[-3] == "/"):
                break
            token = token[:-3] if token.endswith("...") else token[:-1]
        if "/" not in token or "://" in token:
            continue
        token = re.sub(r"(?::\d+){1,2}$", "", token)  # `file:line` and `file:line:column`
        if "\x00" in token:
            continue  # a byte a path cannot hold names no place
        path = Path(token)
        if not path.is_absolute():
            if cwd is None:
                continue
            path = Path(cwd) / path
        try:
            resolved = real(str(path))
        except ValueError, OSError:
            continue
        # the filesystem root covers every absolute path, so it is never a named path
        if resolved == resolved.parent or resolved in above or resolved in seen:
            continue
        seen.add(resolved)
        paths.append(resolved)
    return paths


def _covers(pattern: Path, path: Path) -> bool:
    return path == pattern or pattern in path.parents


def _selects(
    applies: list[str] | None, anchor: Path, cwd: Path | None, prompt_paths: list[Path]
) -> bool:
    if not applies:
        return True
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

    rows: list[dict]
    indexed: list[tuple[int, dict]]
    loaded: dict[str, dict]
    in_force: list[Item]
    shown: list[Item]
    verified: dict[tuple[str, str], object]  # where a quote was found, or None
    latest: dict[str, State]

    @cached_property
    def ids(self) -> set[str]:
        return {item.id for item in self.shown}

    def _quotes(self, item: Item, *, found: bool) -> list[str]:
        return [q for q in item.quotes if bool(self.verified[(item.id, q)]) == found]

    def _agreed(self, item: Item) -> str | None:
        """The agreement state of the item's reading, None when the ledger holds another."""
        state = self.latest.get(item.id)
        if not item.reading or state is None:
            return None
        same = state.sha256 == text_hash(item.reading)
        return state.state if same else None

    def line(
        self,
        item: Item,
        with_reading: bool = True,
        *,
        level: bool = False,
        beside: Container[str] | None = None,
    ) -> str:
        """The item's one line. What the record knows of the item stands before the arrow, where no
        stored text can reach but between `「` and `」`; the reading runs to the end of the line.
        `beside` holds the items shown with it: a goal or limit that is not shown is not named."""
        rules = conventions()["projection"]
        beside = self.ids if beside is None else beside
        marks = [item.level] if level else []
        if item.state != "active":
            marks.append(item.state)
        parts = [f"- {item.id}"] + ([f"({', '.join(marks)})"] if marks else [])
        found, others = self._quotes(item, found=True), self._quotes(item, found=False)
        if found:
            parts.append(_excerpt(found, rules["quote_limit"]))
        if others:
            parts.append(f"unverified {_excerpt(others, rules['quote_limit'])}")
        state = self._agreed(item) if with_reading else None
        told = state not in (None, "corrected", "void")
        if not (found or others or told):
            parts.append("no words recorded")
        links = [("serves", item.serves), ("limited by", item.limited_by)]
        near = [(verb, [i for i in idents if i in beside]) for verb, idents in links]
        if any(idents for _, idents in near):
            said = "; ".join(f"{verb} {', '.join(idents)}" for verb, idents in near if idents)
            parts.append(f"({said})")
        if told:
            parts += [] if state == rules["usual_state"] else [f"({state})"]
            # `「」` and a state in brackets are the record's own marks: a reading that holds them
            # would pass for the person's words, or for confirmed
            reading = CLAIMS.sub("[…] ", item.reading).replace("「", "“").replace("」", "”")
            parts.append(f"→ {_sentence(reading, rules['reading_limit'])}")
        return " ".join(parts)

    def standing(self, item: Item) -> str:
        """What the body does not say of an item, a line for each: how its reading stands, when its
        words were said, and which were not found among the stored messages."""
        said = []
        if item.reading:
            said.append(f"The reading: {self._agreed(item) or 'not in the readings ledger'}.")
        for quote in self._quotes(item, found=True):
            wanted = collapse(quote)
            found_times = [
                (moment(word.get("timestamp"), "a word", StateFault), word.get("timestamp"))
                for word in self.rows
                if word.get("source") in ("own", "control") and wanted in collapse(word["text"])
            ]
            times = [stamp for _, stamp in sorted(found_times, key=lambda pair: pair[0])]
            first, last = local_minute(times[0]), local_minute(times[-1])
            when = f"in {len(times)} messages between {first} and {last}"
            said.append(f"Said {first if len(times) == 1 else when}: 「{quote}」")
        if others := self._quotes(item, found=False):
            said.append(f"Not found among the stored messages: 「{'」「'.join(others)}」")
        return "\n".join(said)


def items_of(loaded: dict[str, dict], readings: dict[str, str]) -> list[Item]:
    """The items built from the items ledger and the latest reading of each, in ledger order,
    without the round trip through Markdown: the ledger's stored fields, numbered by ledger order,
    with the reading, quotes and relations derived as the body parser derives them."""
    rules = conventions()["body"]
    items = []
    for number, (ident, entry) in enumerate(loaded.items(), start=1):
        fields = dict(entry["fields"])
        reading = readings.get(ident)
        if reading is not None:
            fields[rules["reading_label"]] = reading
        item = Item(ident, entry["level"], entry["state"], number, fields)
        _annotate(item, rules)
        items.append(item)
    return items


def read_record(
    body_path: Path,
    ledgers: Ledgers,
    *,
    words: Iterable[dict] | None = None,
    cwd: str | Path | None = None,
    prompt: str | None = None,
    no_directory: bool = False,
) -> RecordRead:
    require_ledger(ledgers)
    loaded = load(ledgers)
    items = items_of(loaded, latest_texts(ledgers))
    live = ledgers.live()
    indexed = live.indexed("words", words)
    rows = [row for _, row in indexed]
    latest: dict[str, State] = {}
    for key, state in ledgers.agreement(words=rows, live=live).items():
        if key[0] not in latest or key[1] > latest[key[0]].version:
            latest[key[0]] = state

    anchor = real(str(repository_root(body_path)))
    cwd_text = str(cwd) if cwd is not None else ""
    try:
        cwd_path = real(cwd_text) if cwd_text else None
    except ValueError, OSError, RuntimeError:
        cwd_path = None
    prompt_paths = [] if no_directory else (_prompt_paths(prompt, cwd_path) if prompt else [])
    scoped = no_directory or cwd_path is not None or bool(prompt and prompt.strip())

    def applies_here(ident: str) -> bool:
        return not scoped or _selects(loaded[ident].get("applies"), anchor, cwd_path, prompt_paths)

    in_force = [i for i in items if i.state in conventions()["body"]["projected_states"]]
    return RecordRead(
        rows=rows,
        indexed=indexed,
        loaded=loaded,
        in_force=in_force,
        shown=[item for item in in_force if applies_here(item.id)],
        verified=verify_quotes(items, ledgers, words=rows, live=live),
        latest=latest,
    )


def project(
    body_path: Path,
    ledgers: Ledgers,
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
        record = read_record(body_path, ledgers, words=words, cwd=cwd, prompt=prompt)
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
        first += ", over budget." if exceeded else "."
        if len(cut) < len(keep):
            first += (
                " One in full, with the times of its words: "
                f"`symphron item show --record {name or 'NAME'} --id ID`."
            )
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
    users: dict[str, list[Item]] = {}
    for item in keep:
        for target in (*item.serves, *item.limited_by):
            users.setdefault(target, []).append(item)
    left = {item.id for item in keep}
    for item in reversed(keep):
        if size() <= budget:
            break
        if item.level not in rules["never_cut"]:
            total -= len(lines[item.id]) + 1
            held[item.level] -= 1
            bare.discard(item.id)
            cut.add(item.id)
            left.discard(item.id)
            # an item left out is no longer named on the others' lines, which only shortens them
            for other in users.get(item.id, ()):
                if other.id in left:
                    total -= len(lines[other.id])
                    lines[other.id] = record.line(other, other.id not in bare, beside=left)
                    total += len(lines[other.id])
    exceeded = size() > budget
    text = [header(exceeded)]
    for level in order:
        here = sorted((i for i in keep if i.level == level and i.id not in cut), key=_line)
        text += [heading(level), *(lines[item.id] for item in here)] if here else []
    return Projection(
        "\n".join(text),
        len(bare),
        len(cut),
        exceeded,
        len(record.in_force) - len(record.shown),
        frozenset(left),
    )


def _line(item: Item) -> int:
    return item.line
