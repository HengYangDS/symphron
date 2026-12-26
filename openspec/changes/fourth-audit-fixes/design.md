## Context

Five read-only audits of 0.10.5 at `06632f6` produced 65 findings with concrete cases. This
Change fixes all of them. Each fix starts with a test that fails first.

## Goals / Non-Goals

**Goals:** every Must fix, Should fix and Nice to have finding is fixed with a regression test.

**Non-Goals:** no new command, no new record format, no change to behaviour for ordinary inputs.

## Decisions

- **Lone surrogates and non-UTF-8 argv:** output encodes with replacement and `item` commands
  refuse invalid argv bytes as a fault; no valid text changes.
- **Empty and repeated flags:** `record init`, `record extend`, `install` refuse an empty value
  for `--body`, `--scope`, `--name` and a repeated single-valued flag, as the other parsers
  already do.
- **`entry_name.program`:** an option operand after a known keyword is never printed as the
  program name; the table of operand-taking options covers the keywords the scanner knows.
- **Hermes flow mappings:** an inline or continuation-line flow mapping is refused in the strict
  scan, so apply never writes a second entry beside it.
- **Destination limits:** only messages actually listed count as told, so a message cut by the
  limit is listed at the next prompt.
- **Old cursors:** the replay that rebuilds a walker's marks rebuilds both words and questions
  marks, keeping the cursor's held questions.
- **State ordering:** the latest restatement for a version is chosen by `(_at, position)`, so
  two restatements of one message order deterministically.

## Risks / Trade-offs

- Refusing malformed rows with a named fault turns some previously silent skips into errors;
  hand-edited ledgers must now be valid.
- Refusing a body field shape the grammar does not know changes `record import` from silently
  dropping a field to refusing the body.
