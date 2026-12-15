## 1. Judge configuration and proposal store

- [x] 1.1 Write failing tests that a `[judge]` table is read from `config.toml` (command, args, timeout), that a malformed table is a judge fault only, and that the hook without `[judge]` writes no proposals ledger; done when they fail on the current code for the stated reason.
- [x] 1.2 Add the optional `[judge]` table to the configuration reader and a `proposals.jsonl` ledger beside the ledgers, keyed so a repeated Stop stores one entry; done when 1.1 passes.

## 2. The hook proposes at the end of a turn

- [x] 2.1 Write failing tests that a Stop with a judge configured runs a stub sidecar once for the person's latest message stored, builds the contract input (message, context from the transcript cut to 4000, empty items, `last_restated`, conventions from the file), stores the answer without touching words, questions or readings, and records abstentions for a missing command, a bad answer, a deadline and unconfigured cases; done when they fail on the current code for the stated reason.
- [x] 2.2 Implement the judge call in `delivery` and wire it after the update in `handle`; done when 2.1 passes and the full suite passes.

## 3. Listing

- [x] 3.1 Write failing tests for `symphron proposals`: cards with message text, abstention lines, the `unrelated` count, `--record`, `--limit`, and the empty case; done when they fail on the current code.
- [x] 3.2 Implement `symphron proposals`; done when 3.1 passes.

## 4. Documentation and close

- [x] 4.1 Document the `[judge]` table and `symphron proposals` in `docs/en/guide.md`, `docs/zh/guide.md` and `CHANGELOG.md` under `[Unreleased]`; done when all three name them.
- [x] 4.2 Answer the independent review of the whole change; done when every finding is answered in code or in `design.md`.
- [x] 4.3 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
