## Why

A second read-only architecture review of `src/symphron` on 2026-12-25 found six places where one
fact still lives in more than one module:

- The hook events each agent answers are stated in `delivery/hook.py`, `delivery/context.py`,
  `install/inspect.py` and the hook error path in `cli.py`. An event the installer writes can be
  ignored by the hook with nothing to catch it.
- `item show` and the field-label check render Markdown and parse it back, so the body grammar has
  two implementations of the item shape; the ledger is the authority but is not the path tested.
- Each item command repeats the lock, body guard, writer check, staging, appending and recovery
  preamble, and `record import` re-implements the append and finish without the recovery.
- `store_words` and `store_questions` each implement "store once under redaction" and their
  presence checks have already diverged in shape.
- The `record` package's internal modules import each other through the package and break cycles
  with function-local imports, so where a name lives is not visible from the import.
- Row validation for readings, words and questions, and items is stated three times, and writing
  and reading validate through different functions.

## What Changes

- One declaration of each agent's hook events and start sources, read by the hook, the installer,
  the classifier and the hook error path.
- `item show` builds the displayed item and reads its standing from the ledger; the field-label
  check uses the body grammar's label rule directly; `parse_body` stays for import.
- One editing transaction owns the lock, the body guard and the writer check for the item
  commands, and `record import` stages, appends and recovers through the same path.
- One ledger store implements the "stored once, never rewritten, never rescanned" policy for the
  words and question ledgers, parameterised by entry shape, key and matching rule.
- Internal modules of `record` import each other directly at module level; the package surface
  carries only what callers outside the package use.
- Readings, words/questions and items validate through one row-checker interface on write and on
  read.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: an import that fails after its first append puts the body back in step with the
  ledger, as an item command already does.

## Impact

`src/symphron/delivery/`, `src/symphron/install/`, `src/symphron/record/`, `src/symphron/cli.py`
and their tests. No public command, output format or on-disk file name changes.
