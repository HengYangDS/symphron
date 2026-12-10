## 1. The reader

- [x] 1.1 Add a reading module with one limit and one read: text nested deeper than the limit is
  refused before the parser runs, text within it is parsed by the interpreter, and brackets inside
  strings or after escapes do not count; done when its tests pass and the depth past the limit is
  refused on the interpreter the suite runs on.
- [x] 1.2 Route every JSON read in the product through it; done when a search for the interpreter's
  parser in `src/` names only the reading module.

## 2. Keep each caller's behaviour

- [x] 2.1 Give the five callers that carry the specs' stated paths a test each — the hook's payload
  through the command, a Claude Code session line counted unreadable, a ledger line that cannot be
  written back, a Hermes allowlist read as unread, and an installation refused — and audit every
  other site's handler by reading it; done when each test fails without the bound and passes with
  it.

## 3. Close

- [ ] 3.1 `openspec validate --all --strict` passes, the full suite passes, and the change is
  archived into `openspec/specs/`.
