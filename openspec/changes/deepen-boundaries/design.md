## Context

The architecture review's six candidates, each a place where one fact has several owners:

- hook events: `delivery/hook.py`, `delivery/context.py`, `install/inspect.py`, `cli.py`;
- item shape: `record/view.py`, `record/item_commands.py`, `record/item_fields.py`,
  `record/item_import.py`;
- item transactions: `record/item_commands.py`, `record/item_import.py`;
- ledger store: `record/record.py` (`store_words`, `store_questions`);
- internal imports: `record/__init__.py` and the modules that import through it;
- row checks: `record/state.py`, `record/items.py`, `record/record.py`.

## Goals / Non-Goals

**Goals:** every fact above has one owner; the installer, hook and error path derive their events
from one declaration; the item commands and import share one transaction; one store implements the
ledger store policy; row checks have one interface; tests call the same interfaces as the code.

**Non-Goals:** no change to the public CLI, to output text, to file names or to ledger formats;
no new dependency; no new capability. The structure rule that names are reached through a
capability's package stays: the package surface stays, and internal modules stop importing
through it.

## Decisions

- **`delivery/events.py` holds the hook-event declaration.** One `AgentEvents` value per agent
  names its start event (when the client has one), its prompt events, its update events and the
  start sources its installer entry matches. `PROJECTED_STARTS` (source to wording) lives beside
  it. `delivery/hook.py`, `delivery/context.py`, `install/inspect.py` (whose `ENTRIES` builds its
  `events` map from it) and the `cli.py` hook error path read it; the `delivery` package exposes
  the declaration.
- **Item from the ledger.** `item show` takes the item from `items_of` and its standing from
  `read_record`; it renders only to print. The label check calls a `view` function built from the
  body grammar's own label rule; `parse_body` remains for import and body verification.
- **One editing transaction.** `item_commands` keeps one context manager that holds the lock,
  loads the ledgers, refuses a hand-edited body and checks the writer; each command then validates
  and calls `_apply`. `record import` calls `_apply` instead of its own append and finish, so a
  failure past its first append runs the same roll-forward.
- **One ledger store.** `record/record.py` has a private store function shared by `store_words`
  and `store_questions`: committed read, row check, presence through exact or redaction-mark
  matching, redaction under the deadline, assembling entries with text, hash and redaction count,
  appending with `seen` and reporting `Unfinished`. Each caller supplies its entries, key, presence
  test and how its scanned text maps into an entry.
- **Direct internal imports.** Modules inside `record` import sibling modules directly at module
  level (`from .state import ...`); the package `__init__` keeps exporting the capability's public
  names for callers outside it. Cycles are removed by moving the shared values to the module that
  owns them rather than by function-local imports.
- **One row checker.** A row descriptor names a ledger's required fields, optional fields and
  their checks; one function validates a row for write and read, and one helper hashes text.
- **Survey.** `tool-survey` for the hook-event declaration (2026-12-25) listed the installed
  skills, the library and the host CLIs; none covers Symphron's own hook events, so the
  declaration is built in the repository. The same survey for the shared row checker listed the
  same tools; none covers Symphron's own ledger rows, so `record/rows.py` is built in the
  repository.

## Risks / Trade-offs

- Rewriting the store merges two presence rules; tests of words and questions cover each shape
  and the redaction-mark matching, so a regression in either shows in its own suite.
- Moving events into one declaration must keep the installed event maps, their order and the
  hook's answers byte-identical; existing hook and install tests cover them.
- Internal import changes touch many modules; the suite and the package-shape test cover them.
- The row-checker consolidation must keep each ledger's error messages and accepted shapes; the
  existing malformed-row tests cover them.

## Migration Plan

None: ledgers, configuration and installed hooks are read and written as they are.
