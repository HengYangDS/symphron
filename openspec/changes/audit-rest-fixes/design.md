## Context

The audit report of 2026-12-17 holds twenty findings. `secret-exits-stalls` landed findings 1 to 5
(secret outlets, three update stalls, gitleaks configuration); `remaining-must-fixes` landed 6, 7,
8, 10 and 11 (case-folded records, rollback backup, non-string form answers, the judge's pick, the
context scan). This Change answers findings 9 and 12 to 20. Each is a local defect at an owner the
report names, and none changes a ledger format.

## Goals / Non-Goals

Goal: each finding answered at its owner, a failing test first for every behaviour change, and the
guides and specs stating what the product does.

Non-goal: reading the asking call of Codex (`request_user_input`) or Hermes (`clarify`) into the
question log (finding 9, second half). The criteria files carry shapes checked against real client
versions, and neither names the asking call; no real session record enters this repository, so a
parser written now would guess. The guides and the Hermes requirement state the actual boundary
until a criteria-checked shape exists. Also excluded: the four smaller items the delivery and CLI
audit left out (`waiting` status field, `ConfigFault` re-export, `review._transcripts`,
per-session ledger rereads).

## Decisions

1. **Confirmation on Codex and Hermes (finding 9).** The question log is extracted only from
   Claude Code's transcript (`questions.py`), and Codex and Hermes produce neither a shown question
   nor a restatement; a control answer there is stored as words but binds no reading. The guides
   (`docs/en/guide.md`, `docs/zh/guide.md`) say so, and the Hermes requirement no longer claims a
   question log. Tests: none needed for a wording change; the state tests already pin that an
   answer without a shown question binds nothing.
2. **The sidecar's deadline (finding 12).** `judge._run` starts the command in a new session
   (`start_new_session=True`) and, on `TimeoutExpired`, kills its process group with `os.killpg`
   and reaps it with a second `communicate()`. A wrapper script that started a model keeps nothing
   after the deadline. The kill stops the sidecar and the processes in its process group; a
   process that starts a session of its own (`setsid`) leaves the group, and the requirement says
   "in its process group" rather than claiming every descendant.
3. **The delivery log (finding 13).** `hook._context` writes a `deliveries.jsonl` line only when
   the projection was made. A failed projection returns the failure context and logs nothing, as
   the Hermes and Codex spec scenarios already state; the `ok` key goes with the line it stood
   for.
4. **`record init` checks before writing (finding 14).** `declare` builds the complete new
   configuration text and passes it to `records(home, today, text=joined)` before creating the
   ledgers folder or writing any file; the record it returns is the one it reports. The hand
   `overlap()` (`config.py`), the duplicate-name check and the sessions loop are deleted because
   `records()` covers them; its messages still name the overlap for the tests. `records()` also
   refuses a session or conversation an in-force record holds when the new record has already
   ended, as the hand check did, and `declare` reports an unreadable `config.toml` as a
   `RecordFault` instead of letting `OSError` or `UnicodeDecodeError` escape.
5. **Stores apply the state check (finding 15).** `state._checked` becomes `checked_rows`, shared;
   `store_words` runs its new entries through it with the words field list before scanning, and
   `store_questions` does the same with the question-log field list. Both import it inside the
   function, as `store_questions` already imports from `symphron.record`. `store_readings` already
   validates through `reading_entry`. The separate hash precheck in `store_words`, which raised
   `ValueError`, is deleted, so a wrong hash is refused by the shared check as `StateFault` like
   every other bad entry.
6. **Installer faults (finding 16).** `_hook_events` reads the document's `hooks` object once and
   passes every event, Symphron's own or another tool's, through `_commands`, so a `null` or other
   non-list event raises `InstallFault`; `plan` refuses the file, `check` reports its entries
   unreadable and `apply` reports it refused and writes nothing into it. `apply` restores on any
   `BaseException`, re-raises an interrupt, and wraps any other error as `InstallFault` with "the
   apply failed". `uninstall` reports a malformed manifest or an item that raises, and goes on
   with the other items.
7. **Linear projection fit (finding 17).** `view.project` keeps a running total of the kept
   items' line weights; shortening an item subtracts the difference and cutting one subtracts its
   weight, so `size()` no longer sums over the whole list. Cut items are recorded by id in a set
   and the kept list is built once at the end, so cutting is linear too. The header stays
   recomputed because its digits change. Tests project three thousand decision items and nine
   thousand cuttable constraint items and assert a bound well under the hook timeout.
8. **The old Claude Code plugin (finding 18).** `adapters/claude-code` predates the installer's
   hook entries; keeping both lets the same hooks be registered twice. The three files and the
   tests that read them (`Plugin` in `tests/test_hook.py`, the plugin timeout test in
   `tests/test_ledger_sessions.py`) are removed. The plugin's shell wrapper was the only place
   that printed "symphron could not run" when the command was missing; the delivery requirement's
   "command cannot run" scenario now says the client's own failed-hook report is the only signal
   and symphron writes nothing.
9. **Ignored flags (finding 19).** `record extend` refuses `--body`; `proposals review` refuses
   `--stats` and `--accepted`; `install` refuses `--output-style` outside `--check` and
   `--reply-form` with `--uninstall`. All exit 2 with the usage on standard error. The parsers
   stay as they are; the missing refusals are the defect.
10. **Dead code (finding 20).** `install/__init__.py` keeps the five names its consumers import
    (`installer.apply`, `uninstall`, `check`, `plan`, `InstallFault`; tests import `apply`,
    `check`, `plan`, `uninstall`, `InstallFault`); the rest leave `__all__` and the module.
    `record.verify` uses the same chain walk as `committed_entries` through one reader with a
    strict-tail option, so the copied loop goes. `install.TIMEOUT` reads `extraction.conventions()`
    instead of parsing `conventions.toml` again. `context.claude_code_previous_message` becomes
    the function itself, without a one-line forwarder.

## Risks / Trade-offs

- Removing `overlap()` changes which message a refused `record init` prints: `records()` words it
  "overlap" and names both records; the tests look for "overlap" and still match.
- A store that used to accept a message the state refuses now raises `StateFault` during the
  update. The update fails visibly, with the status naming the entry, instead of storing a line
  that blocks every later projection.
- Killing the sidecar's process group sends `SIGKILL`. A sidecar that needs cleanup on timeout
  gets none; the alternative is a process that outlives the hook's time budget.
- `start_new_session=True` works on POSIX hosts; the repository targets macOS and Linux.
- With the plugin gone, a missing `symphron` command relies on the client showing its own hook
  failure; the installed entry does not print a fallback line. A sidecar that calls `setsid` can
  leave the killed process group.
- The projection time bounds (1.0 s for three thousand and nine thousand items) are wall-clock
  checks; on the measured host the new code takes about 0.1 s and 0.2 s, and the old code takes
  over a second.

## Verification

`PYTHONPATH=src python3.14 -m unittest discover -s tests` passes with new tests in
`tests/test_judge_proposals.py` (the sidecar's child dies at the deadline), `tests/test_hook.py`,
`tests/test_hook_hermes.py`, `tests/test_hook_codex.py` (no delivery logged when the projection
fails), `tests/test_record_declare.py` (a refused init leaves the configuration and note untouched, an
in-force session is refused for an ended record, an unreadable configuration is reported),
`tests/test_cli_refusals.py` (`record extend --body`, `proposals review --stats` and the
operation-inapplicable `install` flags exit 2), `tests/test_record_secrets.py` (stores refuse times without a zone and missing fields),
`tests/test_install_safety.py` (a null event is a fault, any exception rolls back, an uninstall
item error is reported), `tests/test_record.py` (a wrong hash raises `StateFault`, a corrupt
zero-line head is a fault), `tests/test_hook_hermes.py` and `tests/test_hook_codex.py` (no
question log), and `tests/test_view.py` (three- and nine-thousand-item projections within the
bound). `openspec validate --all --strict` passes.
