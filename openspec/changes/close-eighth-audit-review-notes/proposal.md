## Why

The independent review of `eighth-audit-fixes` (fa7ff5a..c32e297) found no functional error,
but left one Important and one Minor finding and three low-risk notes: the new both-sides
redaction matcher walks one character at a time through wildcards, so long texts take seconds
(about 1.25 s for two 2000-character runs); the install entry-name fix misses fd-prefixed
redirections with a separate target and here-docs; `isSidechain` sits in code rather than in
the criteria; the archived design claims a shared label helper that `items.py` does not use;
and `symphron --json --json` reports an unknown command instead of invalid arguments.

## What Changes

- `record/redact.py`: match at literal-run granularity, jumping between tokens with `str.find`
  instead of stepping a character at a time through a wildcard; add a long-text test.
- `install/entry_name.py`: strip the optional fd prefix before checking whether a redirection
  takes a separate target, add `<<`, `<<<` and `<<-` to the operand set, and cover the cases.
- `criteria/claude-code.toml`: declare `user_unshown_flags = ["isSidechain"]` and read it in
  `extraction/claude_code.py` and `extraction/claude_code_text.py`.
- The archived `eighth-audit-fixes` design states the label rule as the code implements it.
- `cli.py`: a repeated `--json` with no command is invalid arguments.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,install,extraction,cli}` and `tests/`, plus the
archived `eighth-audit-fixes` design wording, within each file's 500-code-line limit.
