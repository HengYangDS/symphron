"""The one command-line flag reader: single-valued flags, repeated flags and switches, with the
same refusal rules for every command."""


def parse_flags(argv, *, flags=(), repeated=(), switches=(), dash_values=False):
    """Split argv into single-valued fields, repeated lists and chosen switches; None when a flag
    is unknown or repeated, lacks a value, or takes a value starting with '-' where the command
    does not allow one."""
    fields: dict[str, str] = {}
    lists: dict[str, list[str]] = {flag: [] for flag in repeated}
    chosen: set[str] = set()
    index = 0
    while index < len(argv):
        flag = argv[index]
        if flag in switches:
            if flag in chosen:
                return None
            chosen.add(flag)
            index += 1
            continue
        if flag not in flags and flag not in lists:
            return None
        if index + 1 >= len(argv):
            return None
        value = argv[index + 1]
        if value == "" or (value.startswith("-") and not dash_values):
            return None
        if flag in lists:
            lists[flag].append(value)
        elif flag in fields:
            return None
        else:
            fields[flag] = value
        index += 2
    return fields, lists, chosen


def asks_json(argv, value_flags):
    """Whether `--json` is given as a switch, not as the value of a flag before it."""
    index = 0
    while index < len(argv):
        if argv[index] == "--json":
            return True
        index += 2 if argv[index] in value_flags else 1
    return False
