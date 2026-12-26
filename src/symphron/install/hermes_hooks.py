"""The line editor behind Hermes's hook entries. Hermes keeps them as YAML in a top-level `hooks:`
mapping; the standard library has no YAML writer, so this editor reads and edits only that block,
keeps every other line as it was, and refuses a structure it cannot account for instead of guessing
at it."""

from __future__ import annotations

import re
from pathlib import Path

from . import entry_name
from .faults import InstallFault

EVENT_INDENT = "  "
ITEM_INDENT = "    "


def _lines_of(text: str, path: Path) -> list[str]:
    if text.startswith("\ufeff"):
        raise InstallFault(f"{path} starts with a byte-order mark")
    if "\r" in text:
        raise InstallFault(f"{path} does not use plain line endings")
    return text.split("\n")


def _hooks_key(lines: list[str], path: Path) -> int:
    """The line of the file's top-level `hooks:` key, or -1 when it has none."""
    found = []
    for index, line in enumerate(lines):
        if not line or line[0] in " \t#-":
            continue
        head, colon, _ = line.partition(":")
        if colon and head.strip().strip("'\"") == "hooks":
            found.append(index)
    if len(found) > 1:
        raise InstallFault(f"{path} holds more than one top-level `hooks:` key")
    if not found:
        return -1
    tail = lines[found[0]].partition(":")[2].strip()
    if tail and not tail.startswith("#"):
        raise InstallFault(f"{path}'s `hooks:` value is not a block mapping")
    return found[0]


def _check_block(block: list[str], path: Path) -> None:
    """Refuse a `hooks:` body that is not a block mapping of keys at two spaces."""
    seen_key = False
    for line in block:
        body = line.lstrip(" ")
        if not body.strip() or body.strip().startswith("#"):
            continue
        if "\t" in line:
            raise InstallFault(f"{path}'s `hooks:` block is indented with tabs")
        indent = len(line) - len(body)
        if indent == len(EVENT_INDENT):
            if body[0] == "-" or ":" not in body or not body.partition(":")[0].strip():
                raise InstallFault(f"{path}'s `hooks:` value is not a block mapping")
            seen_key = True
        elif indent > len(EVENT_INDENT) and seen_key:
            continue
        else:
            raise InstallFault(f"{path}'s `hooks:` value is not a block mapping")


def _ignorable(line: str) -> bool:
    """A blank line or a comment, which a new entry is placed before."""
    return not line.strip() or line.lstrip().startswith("#")


def _hooks_block(lines: list[str], path: Path) -> tuple[int, int]:
    """The half-open range of the lines under the `hooks:` key, or (-1, -1) when it is absent.
    Comments and blank lines at any indent are scanned past, but only an indented line of content
    extends the block, so a comment that belongs to the next top-level key stays outside it."""
    key = _hooks_key(lines, path)
    if key < 0:
        return (-1, -1)
    last, scan = key + 1, key + 1
    while scan < len(lines):
        line = lines[scan]
        if _ignorable(line):
            scan += 1
            continue
        if line[0] not in " \t":
            break
        last = scan + 1
        scan += 1
    _check_block(lines[key + 1 : last], path)
    return (key + 1, last)


def _hook_spots(
    lines: list[str], begin: int, end: int, path: Path, events: dict
) -> dict[str, tuple[int, str]]:
    """event -> (its key's line, the text after its colon) for the events this editor owns."""
    spots: dict[str, tuple[int, str]] = {}
    for index in range(begin, end):
        line = lines[index]
        if not line.startswith(EVENT_INDENT):
            continue
        rest = line[len(EVENT_INDENT) :]
        if not rest or rest[0] in " \t#-":
            continue
        name, colon, tail = rest.partition(":")
        name = name.strip().strip("'\"")
        if not colon or name not in events:
            continue
        if name in spots:
            raise InstallFault(f"{path} holds `{name}` more than once")
        spots[name] = (index, tail.strip())
    return spots


def _event_area(lines: list[str], begin: int, end: int, key: int) -> tuple[int, int]:
    """The half-open range of the lines under one event key, up to the next line of content at the
    event key's indent or above. Comments and blank lines at any indent are scanned past."""
    stop = key + 1
    while stop < end:
        line = lines[stop]
        if _ignorable(line):
            stop += 1
            continue
        if len(line) - len(line.lstrip(" ")) <= len(EVENT_INDENT):
            break
        stop += 1
    return (key + 1, stop)


def _items(
    lines: list[str], first: int, stop: int, path: Path, event: str, *, strict: bool = True
) -> list[tuple[int, int]]:
    """The half-open line spans of one event's list items. Strictly, any content line that is
    neither an item at the list's indent nor a continuation indented deeper is refused; a lenient
    scan names the other programs in an event this editor does not write and skips other lines."""
    spans: list[tuple[int, int]] = []
    for index in range(first, stop):
        line = lines[index]
        body = line.lstrip(" ")
        if not body.strip() or body.startswith("#"):
            continue
        indent = len(line) - len(body)
        if indent > len(ITEM_INDENT):
            if not spans:
                if strict:
                    raise InstallFault(f"{path}'s `{event}` is not a block list")
                continue
            spans[-1] = (spans[-1][0], index + 1)
            continue
        if indent == len(ITEM_INDENT) and (body.startswith("- ") or body.rstrip() == "-"):
            spans.append((index, index + 1))
            continue
        if strict:
            raise InstallFault(f"{path}'s `{event}` is not a block list")
    for position, (start, last) in enumerate(spans):
        limit = spans[position + 1][0] if position + 1 < len(spans) else stop
        while (
            last < limit
            and lines[last].lstrip(" ").startswith("#")
            and len(lines[last]) - len(lines[last].lstrip(" ")) > len(ITEM_INDENT)
        ):
            last += 1
        spans[position] = (start, last)
    return spans


def _item_fields(
    lines: list[str], first: int, last: int, path: Path, event: str, *, strict: bool = True
) -> list[str]:
    """The top-level fields of one list item: the text after the dash, and the lines indented two
    spaces past the dash. A flow-style item is refused: this editor reads only block mappings; a
    lenient scan skips it, since it names another program in an event this editor does not write."""
    inline = lines[first][len(ITEM_INDENT) + 1 :].strip()
    if inline[:1] in ("{", "["):
        if not strict:
            return []
        raise InstallFault(f"{path}'s `{event}` holds a flow-style item this editor cannot read")
    fields = [inline] if inline and not inline.startswith("#") else []
    for line in lines[first + 1 : last]:
        if not line.startswith(ITEM_INDENT + "  "):
            continue
        field = line[len(ITEM_INDENT) + 2 :]
        if not field or field[0] in " \t#":
            continue
        fields.append(field)
    return fields


def _scalar(text: str) -> str | None:
    """One YAML field's scalar value: quoted, bare up to a comment, or absent."""
    value = text.strip()
    if not value or value.startswith("#"):
        return None
    if value[:1] in ("'", '"'):
        close = value.find(value[0], 1)
        return value[1:close] if close > 0 else None
    return value.split(" #", 1)[0].strip()


def _field(fields: list[str], name: str) -> str | None:
    for field in fields:
        key, colon, tail = field.partition(":")
        if colon and key.strip().strip("'\"") == name:
            return _scalar(tail)
    return None


def _span_command(
    lines: list[str], span: tuple[int, int], path: Path, event: str, *, strict: bool = True
) -> str | None:
    return _field(_item_fields(lines, *span, path, event, strict=strict), "command")


def states(text: str, path: Path, events: dict, command: str, timeout: int) -> dict[str, str]:
    """Each event as `present` (exactly one entry with this command, its timeout the declared
    one), `stale` (any other number of entries with this command, or one with another timeout) or
    `missing` (none). A second entry would run the hook twice, so the apply replaces it."""
    lines = _lines_of(text, path)
    report = {event: "missing" for event in events}
    begin, end = _hooks_block(lines, path)
    if begin < 0:
        return report
    for event, (key, tail) in _hook_spots(lines, begin, end, path, events).items():
        if tail and not tail.startswith("#"):
            raise InstallFault(f"{path}'s `{event}` is not a block list")
        first, stop = _event_area(lines, begin, end, key)
        own = [
            span
            for span in _items(lines, first, stop, path, event)
            if _span_command(lines, span, path, event) == command
        ]
        if len(own) == 1 and _field(_item_fields(lines, *own[0], path, event), "timeout") == str(
            timeout
        ):
            report[event] = "present"
        elif own:
            report[event] = "stale"
    return report


def other_commands(text: str, path: Path, command: str) -> dict[str, str]:
    """Every event the `hooks:` block holds, and the programs the entries there run that are not
    Symphron's, joined in the order they sort."""
    lines = _lines_of(text, path)
    found: dict[str, str] = {}
    begin, end = _hooks_block(lines, path)
    if begin < 0:
        return found
    spots = []
    for index in range(begin, end):
        line = lines[index]
        if not line.startswith(EVENT_INDENT):
            continue
        rest = line[len(EVENT_INDENT) :]
        if not rest or rest[0] in " \t#-":
            continue
        name, colon, _ = rest.partition(":")
        name = name.strip().strip("'\"")
        if colon and name:
            spots.append((name, index))
    for event, key in spots:
        first, stop = _event_area(lines, begin, end, key)
        names = set()
        for span in _items(lines, first, stop, path, event, strict=False):
            value = _span_command(lines, span, path, event, strict=False)
            if value and value != command:
                names.add(entry_name.program(value))
        if names:
            found[event] = ", ".join(sorted(names))
    return found


def with_entries(
    text: str, path: Path, events: dict, command: str, timeout: int
) -> tuple[str, list[str], list[str], bool]:
    """The text with each missing or stale event's entry added or refreshed; returns the events
    changed, the event keys the edit created, and whether it created the `hooks:` block itself."""
    found = states(text, path, events, command, timeout)
    added = [event for event in events if found[event] != "present"]
    if not added:
        return (text, [], [], False)
    lines = _lines_of(text, path)
    entry = [f"{ITEM_INDENT}- command: '{command}'", f"{ITEM_INDENT}  timeout: {timeout}"]
    begin, end = _hooks_block(lines, path)
    if begin < 0:
        block = ["hooks:"]
        for event in added:
            block.extend([f"{EVENT_INDENT}{event}:", *entry])
        at = len(lines) - 1 if lines[-1] == "" else len(lines)
        lines[at:at] = block
        return ("\n".join(lines), added, list(added), True)
    created: list[str] = []
    for event in added:
        begin, end = _hooks_block(lines, path)
        spots = _hook_spots(lines, begin, end, path, events)
        if event in spots:
            first, stop = _event_area(lines, begin, end, spots[event][0])
            own = [
                span
                for span in _items(lines, first, stop, path, event)
                if _span_command(lines, span, path, event) == command
            ]
            if own:
                at = own[0][0]
                for start, last in reversed(own):
                    del lines[start:last]
                lines[at:at] = entry
                continue
            at = stop
            while at > first and _ignorable(lines[at - 1]):
                at -= 1
            lines[at:at] = entry
        else:
            at = end
            while at < len(lines) and _ignorable(lines[at]) and lines[at].startswith(ITEM_INDENT):
                at += 1
            lines[at:at] = [f"{EVENT_INDENT}{event}:", *entry]
            created.append(event)
    return ("\n".join(lines), added, created, False)


def without_entries(
    text: str,
    path: Path,
    events: dict,
    command: str,
    added: list[str],
    created: list[str],
    block: bool,
) -> str:
    """The text with Symphron's entries removed, the event keys the run created dropped when
    nothing remains under them, and the `hooks:` key dropped when the run created it."""
    lines = _lines_of(text, path)
    for event in added:
        if event not in events:
            continue
        begin, end = _hooks_block(lines, path)
        if begin < 0:
            continue
        spots = _hook_spots(lines, begin, end, path, events)
        if event not in spots:
            continue
        key = spots[event][0]
        first, stop = _event_area(lines, begin, end, key)
        own = [
            span
            for span in _items(lines, first, stop, path, event)
            if _span_command(lines, span, path, event) == command
        ]
        removed = 0
        for start, last in reversed(own):
            removed += last - start
            del lines[start:last]
        if event in created and not any(line.strip() for line in lines[first : stop - removed]):
            lines.pop(key)
    if block:
        begin, end = _hooks_block(lines, path)
        if begin >= 0 and not any(lines[index].strip() for index in range(begin, end)):
            lines.pop(begin - 1)
    return "\n".join(lines)


AUTO_ACCEPT = "hooks_auto_accept"
# A top-level line that names the key: bare or in matching quotes, its colon followed by a blank.
AUTO_ACCEPT_LINE = re.compile(
    r"""(?P<q>['"]?)hooks_auto_accept(?P=q)[ \t]*:(?:[ \t]+(?P<tail>.*))?"""
)
# Hermes accepts a string opt-in when its stripped, lower-cased text is one of these.
TRUTHY = {"1", "true", "yes", "on"}
# The plain words YAML 1.1 loads as true; any other plain word loads as a string or a number.
PLAIN_TRUE = {"true", "yes", "on"}
PLAIN_WORD = re.compile(r"[A-Za-z0-9_.~+][A-Za-z0-9_.~+-]*")


def auto_accept(text: str, path: Path) -> bool:
    """Whether the top-level `hooks_auto_accept` accepts every hook, read as Hermes reads one plain
    line of it. A value that is not one word or one quoted string on the key's own line, a second
    key, or a line that names the key without being one is refused rather than guessed at."""
    lines = _lines_of(text, path)
    refused = InstallFault(f"{path}'s `{AUTO_ACCEPT}` cannot be read")
    found = []
    for index, line in enumerate(lines):
        bare = line.lstrip("'\"")
        if line[:1] in ("", " ", "\t", "#", "-") or not bare.startswith(AUTO_ACCEPT):
            continue
        if bare[len(AUTO_ACCEPT) : len(AUTO_ACCEPT) + 1] not in ("", ":", "'", '"', " ", "\t"):
            continue
        match = AUTO_ACCEPT_LINE.fullmatch(line)
        if match is None:
            raise refused
        found.append((index, (match["tail"] or "").strip()))
    if not found:
        return False
    following = [line for line in lines[found[-1][0] + 1 :] if line.strip()[:1] not in ("", "#")]
    if len(found) > 1 or (following and following[0][0] in " \t-"):
        raise refused
    value = found[0][1]
    if not value or value.startswith("#"):
        return False
    if value[0] in "'\"":
        inner, closed, rest = value[1:].partition(value[0])
        if not closed or "\\" in inner or (rest.strip() and not re.match(r"[ \t]+#", rest)):
            raise refused
        return inner.strip().lower() in TRUTHY
    word = re.split(r"[ \t]#", value, maxsplit=1)[0].strip()
    if not PLAIN_WORD.fullmatch(word):
        raise refused
    return word.lower() in PLAIN_TRUE
