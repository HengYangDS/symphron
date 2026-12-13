## Why

An independent review of `src/symphron/record/state.py`, by a session that had not seen it, found
eleven defects in how an answer is bound to a version, and in how the store, the computation and the
body reader agree on what a reading is. Two are live on this host. The guard for "a prose question
was also asked in the turn" exempts one tool by name — `AskUserQuestion` — although the criteria
already say which controls answer several questions per record, so a Hermes `clarify` or a Codex
`question_reply` answer is held back to `to_verify` where the criteria say it is bound. The body
reader does not read the bold field form (`- **Reading（…）** — …`), which the live pilot list uses, so
those readings never reach the readings ledger or the projection.

## What Changes

- The latest answer to a version decides its state, whatever channel the answer came through; two
  answers at the same moment that disagree stop the computation.
- Control answers and typed confirmations are classified by one table, matched on the whole answer
  after trimming and dropping trailing sentence punctuation.
- The guard for another question in the turn applies to choice controls; a control whose criteria
  say its record answers several questions is exempt.
- A control reply that lacks its question or its control name stops the computation.
- A question whose text names more than one version binds none; the answer is reported to verify.
- `store_readings` refuses every entry `compute` would refuse; one check serves both.
- The body reader reads the bold field form. An item whose identifier no marker can name is still
  read, and the projection says its reading cannot be confirmed.
- A restatement wrapped between two Chinese characters compares equal to the stored reading.
- The computation indexes the ledgers instead of rescanning them for each row, and the package reads
  its conventions once per process.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the agreement computation, the readings store and the body reader.

## Impact

- Code: `src/symphron/record/state.py`, `src/symphron/record/view.py`,
  `src/symphron/record/record.py`, `src/symphron/extraction/questions.py`,
  `src/symphron/delivery/hook.py`, `src/symphron/conventions.toml`.
- Tests: `tests/test_state.py`, `tests/test_state_answers.py`, `tests/test_view.py`.
- The pilot lists on this host keep parsing, and their computed states do not change. The readings
  they write in the bold form (twelve in one list on 12-13) become visible to the projection and are
  stored as version 1 at the next run.
- A typed confirmation that runs on in words ("同意，但…") no longer counts; the reading stays
  pending and is shown again.
