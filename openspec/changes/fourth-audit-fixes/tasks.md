## 1. Command line, screen and reading

- [x] 1.1 Write failing tests for lone-surrogate output, the hook output and import fallback,
      empty `--body`/`--scope`/`--name`, repeated single-valued flags, `wrap` with leading spaces,
      the single install usage, `--json` as a value, tabs in `display_width` and non-UTF-8 argv.
- [x] 1.2 Fix `cli.py`, `screen/__init__.py`, `screen/layout.py`, `record/item_cli.py` and the
      stamp and flag helpers; done when task 1.1's tests pass.

## 2. View and delivery

- [x] 2.1 Write failing tests for `standing` ordering, non-text `source`, empty and NUL `cwd`,
      `changes` naming a cut item, unknown body field shapes, `_prompt_paths` duplicates, a failed
      status without a time, Hermes non-text `cwd` and a NUL `transcript_path`.
- [x] 2.2 Fix `record/view.py`, `record/changes.py`, `delivery/hook.py`,
      `delivery/session_state.py` and `extraction/extraction.py`; done when task 2.1's tests pass.

## 3. Record core

- [x] 3.1 Write failing tests for the latest restatement by time and position, destination
      `OSError`, an `Applies to` NUL, malformed committed rows, the destination limit, a destination
      without `to`, a words row without `sha256`, `item add --reading` impact, reading-row
      validation, U+2028/U+2029, boolean integers and the unused `held` tuple.
- [x] 3.2 Fix `record/state.py`, `record/destinations.py`, `record/items.py`,
      `record/record.py`, `record/item_cli.py`, `record/item_commands.py`, `record/item_fields.py`
      and `record/rows.py`; done when task 3.1's tests pass.

## 4. Install

- [x] 4.1 Write failing tests for a carrier read error, a Hermes flow continuation, `:#`, option
      operands in `entry_name.program`, duplicate Hermes fields, an unknown manifest kind, the
      write hash, an unchanged block drift, a pre-existing empty `hooks`, unreadable skills, a
      record fault in `served`, the output-style fix, an absent block waiting, trust temporary
      failure and disabled with modified, Hermes blank lines, `plan`/`apply` comparison, `_scalar`
      trailing text and the sorted docstrings.
- [x] 4.2 Fix the `install/` modules; done when task 4.1's tests pass.

## 5. Extraction

- [x] 5.1 Write failing tests for an old cursor's marks, `_prompt` classification, origin and
      promptSource before left-out returns, the whole question read's repeat judgement, a dismissed
      form without answers, `turn_ended` instants, the `seen` key without `sessionId`, Hermes
      `_said` displayed text, `hermes_chats` typed display kinds and the Codex goal trigger clue.
- [x] 5.2 Fix the `extraction/` modules; done when task 5.1's tests pass.

## 6. Verification

- [x] 6.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 6.2 Run the readiness proof on the committed head; done when it reports pass.
