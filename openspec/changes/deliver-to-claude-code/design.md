## Context

`product-form-v3.md` 5.5 (what each agent offers and who approves a hook), 5.6 (install and uninstall), `record-format.md` 4 (where the record lives). Measured on this host's largest session record (2026-11-21 06:17): extraction 0.7 s, question log 1.4 s, projection 0.04 s; storing the words a second time 19.8 s before this change, 0.01 s after.

## Goals / Non-Goals

**Goals:** put the projection in front of a Claude Code session at each prompt and after a resume or a compaction, through a thin plugin whose hooks call the installed command; keep the ledgers current from the session's own record at the end of each turn without blocking the turn; make storing words scan only what is new; say in the projection when the ledgers were last updated or that the update failed.

**Non-Goals:** installing the plugin into any running session (that is the person's step); the Codex delivery check; a cache of the projection; changing what the record means.

## Decisions

- **Update at the end of a turn, project at the start.** The `Stop` hook extracts the words and the question log from the transcript and stores what is new; the prompt hook only projects. A prompt then waits about 0.05 s, not 2 s; the cost is that an answer the person just typed counts from the end of the turn it starts, which is when the agent can first act on it anyway.
- **The ledger's health travels with the projection.** The last update's time and outcome are kept beside the ledgers; the projection's first lines say when the ledgers were last updated or that the update failed and why. A failed projection is replaced by a short context naming the failure and the body's path. Nothing is silently skipped.
- **Configuration mirrors the pilot.** `config.toml` in the symphron folder (`SYMPHRON_HOME`, by default `~/.config/symphron`) lists records: a body, a ledger folder (by default under the symphron folder, kept out of any repository because it holds the person's words), the sessions it serves and an end date. A session not listed, or past its date, gets nothing.
- **The plugin is thin.** Its hooks call the installed `symphron` command; the plugin holds no logic, so updating the product does not change the hook definition the person approved.
- **A redacted word is scanned again, not hashed.** Storing compares an already stored message by its hash only when nothing was redacted from it; one that held a secret is scanned again, so that no hash of a text holding a secret is kept.

## Risks / Trade-offs

- A turn that ends without the `Stop` hook running (a crash) leaves the ledgers one turn behind → the next turn's end catches up; the header shows the update time.
- The plugin calls a command on `PATH` → installing the product puts it there; the install command checks it.

## Decisions after the first review (2026-11-21)

One independent seat found 23 defects; each is fixed test-first or decided here. The full list is kept outside the repository.

- **The head is the commit point.** Readers read the lines the head records and nothing after them; an append interrupted before its head leaves lines that readers ignore, `verify` reports and the next writer moves to `<ledger>.uncommitted`. A ledger with lines and no head stays a fault, so a deleted head cannot empty a ledger silently. Readers take no lock: the head is replaced in one step after the lines it commits.
- **Writers wait for a lock only so long** (`[ledger] lock_wait_seconds`), and a new reading version is numbered inside the readings ledger's lock.
- **One status per session, replaced in one step.** It says `running` before the update starts, so an update the agent stops shows as unfinished; then `done` or `failed`. Two sessions sharing a record each see their own last outcome.
- **Questions before words, and nothing before both readings succeed.** A reader may see a question whose answer is not stored yet, never an answer without its question. A record line that is not readable JSON fails the update, as an unknown shape does.
- **The update has its own limit** (`[hook] update_seconds`), shorter than the Stop hook's timeout; words scanned by then are stored and the next turn's end continues.
- **The configuration is checked whole.** Absolute paths, a list of plain session ids, an end date written as a date, unique names and ledgers, one record in force per session. A configuration that cannot be used is named to the person on each prompt; no session is served until it is fixed.
- **A missing command is named to the agent.** The prompt and session-start hooks fall back to one line saying symphron could not run; the plugin still holds no logic of the product.
- **Not changed: words keep the session they were said in.** A transcript that holds another session's messages (a fork's copies) stores them under that session; they are the same person's words, so they count when quotes are checked.
- **Not changed: long quotes are excerpted by design.** The header says how long a quote may be before it ends in […]; "shortened" counts items shortened to their quotes to fit the budget.

## Decisions when carried onto the released base (2026-12-08)

The change was drafted on 2026-11-21 and carried onto the base that released 0.1.0, which had split extraction by agent, added the Codex delivery check and moved packaging to hatchling.

- **Two gates for now, one later.** The Codex delivery check still acts in the directories listed in `enabled.json`; the Claude Code hook serves the sessions listed under records in `config.toml`. When Codex gets the projection through the same hook entry, its check moves to `config.toml` and `enabled.json` goes away. Nothing of that is built here.
- **Packaging stays on hatchling.** Its wheel takes the whole package directory, so every data file ships unless an ignore line or a build setting narrows it; the packaging test checks those, in place of a setuptools data list.
- **Every file fits the 100-column gate.** Long strings are split where a sentence allows; their text is unchanged.

## Answers to the independent review of the carried change (2026-12-08)

One seat that had not seen the change read it on another model. Its findings, and where each is answered:

- **A crash inside the first append left every later read and write failing.** A new ledger now gets its head (`0` lines) before its first line, so an interrupted first append is an ordinary interrupted append: the next writer moves the lines aside and readers see none. A ledger with lines and no head is therefore a deleted head, and stays a fault. Test: `test_a_crash_inside_the_first_append_leaves_a_whole_append`.
- **The scanner could run past the update's limit.** The store's deadline now bounds the version check as well as each text, and a store whose deadline has passed starts no scanner at all. Test: `test_the_scanner_is_not_started_past_the_deadline`.
- **The question log was stored without scanning.** A question or restatement the agent wrote can hold a secret it restated; the question log now goes through the same scanner, and an entry that changed is stored with the hash of its redacted text. Test: `test_a_question_holding_a_secret_is_stored_redacted`.
- **Stored redacted messages were scanned before this turn's new ones.** New messages are scanned first, so a turn that reaches its limit still stores what the turn added. Test: the existing `test_stored_messages_are_not_scanned_again`, whose expected order changed.
- **A faulty `config.toml` is named to every session, listed or not.** Decided: the fault is the person's to fix, and a session that is not served cannot otherwise learn why the record is missing. Not changed.
- **No test builds a wheel.** Decided: the proof's toolchain has no network and its environment carries only the declared tools, so a wheel is not built there. What the packaging test proves is what makes the wheel complete under hatchling: the wheel target takes the whole package directory, no build setting narrows it, and no ignore line matches a data file. Building a wheel on a developer machine is the release's own step.
