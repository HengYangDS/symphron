# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Lock ETHOS `0.3.0-beta.3` instead of `0.3.0-beta.2` and rebind the hook runtime to it. No
  specification requirement changes (`skip_specs`).
- Lock ETHOS `0.3.0-beta.2` instead of `0.3.0-beta.1` and rebind the hook runtime to it. No
  specification requirement changes (`skip_specs`).

## [0.11.0] - 2026-12-27

### Added

- `symphron entry withdraw --record NAME --ledger words|questions --message ID [--agent AGENT
--session ID]` withdraws a stored words or question entry: it appends a withdrawal to
  `withdrawals.jsonl`, and from then on the agreement state, quote evidence, the projection,
  destination listing and `destination set` ignore that message while its rows stay in their
  ledger. A message the named ledger does not hold, or one already withdrawn, is refused. A
  withdrawal cannot be undone.

### Fixed

- Command line and screen: `wrap` terminates and keeps its width with tabs; `destination list`
  orders across records before `--limit`; destination commands catch a busy ledger; empty flag
  values and `--limit` spellings are validated alike; `--json` is not moved past a value; emoji
  joiners and variation selectors count zero; a human log record stays on one line.
- View and reading: extreme and non-padded stamps convert; colon fields read full-width
  parentheses and colons; labels that look like bold markup are refused; every field keeps its
  continuation lines; a NUL body value is refused; `_sentence` handles more endings; prompt paths
  split on punctuation; `read_record` survives an unavailable home.
- Record and delivery: a NUL in a field label or value is refused; held state validates its
  `shown` and `unread`; a same-second control reply blocks a typed confirmation; the replacement
  projection resets held; the state computation skips non-reading rows; a partly marked
  restatement is not bound; question rows validate kind, control and call id; head line counts
  refuse booleans and negatives; absolute Plan paths stay in the root; import rollback replaces
  the body; init refuses any existing ledger file; own word rows are validated; a question store
  rollback and a status failure keep their state; raw ledger marks are written safely; a failed
  forget leaves no stale held file.
- Install: a drifted uninstall keeps pre-existing empty hook event keys; a non-mapping Hermes root
  is refused; legal YAML quoting and nested fields are read; state-directory errors become report
  failures; permission errors are not reported absent; a stale entry still names the missing
  record; trust checks the deadline on every line; an unreleased run sets waiting; resolved parent
  folders are recorded.
- Extraction: a same `(uuid, timestamp)` record with different content is refused; a Hermes
  deadline read skips unread copies and checks their roles; left-out rows do not enter `prior`; a
  user record must have role `user`; a relayed message needs a string sender; a blank clarify
  answer counts as unanswered; the replay fast path waits for an unfinished replay; form answers
  must name asked questions; a deadline at EOF reports the end.

## [0.10.6] - 2026-12-26

### Fixed

- Command line, screen and reading: a lone surrogate in output is written as U+FFFD; a hook
  exits 0 when its input is closed and when its output or import fails; empty `--body`,
  `--scope` and `--name` values and repeated single-valued flags are refused; `wrap` adds no
  empty line at a leading space; the install usage line is written once; tab stops count in
  `display_width`.
- Record and delivery: `standing` orders words by instant; a cut item is not named by `changes`;
  the latest restatement is chosen by time and position; `Approval` destinations with a NUL or
  without `to` are refused; `item add --reading` names its impact when the reading fails;
  `--json` is accepted before the command; a malformed `SessionStart` source changes nothing.
- Install: a carrier read error is refused; a Hermes flow continuation or duplicate field is
  refused; option operands are never named as the program; an unknown manifest kind is refused;
  an uninstall keeps a pre-existing empty `hooks`; a non-canonical reply-form block is reported
  as a replacement by both plan and apply.
- Extraction: an old cursor rebuilds both walkers' marks and resumes an interrupted replay;
  queued prompts finish hanging questions; `turn_ended` compares instants; a dismissed form
  without answers is counted; Hermes `_said` compares displayed text and unwraps refused copies;
  `hermes_chats` includes typed display kinds; the Codex goal clue names the turn trigger.

## [0.10.5] - 2026-12-26

### Changed

- The repository runs ETHOS 0.3.0-beta.1: `.config/mise/config.toml` declares it in place of
  0.2.0, and native `mise lock` holds it with the same three platforms. `openspec/config.yaml`
  gains the paradigm's shared design rule on derived measures and protected outcomes. The
  third-party tools move to the latest stable releases the 24-hour age admits: uv 0.14.0, ruff
  0.17.8, OpenSpec 2.4.2; `uv.lock` moves pygments to 2.21.1. No requirement of a specification
  changes (`skip_specs`).

### Fixed

- Command line and screen: output to a closed pipe ends silently; `symphron hook` exits 0 when
  its standard input is closed or unreadable; `NO_COLOR` set to any value disables colour; a JSON
  log line keeps its own level, logger and message over extra attributes; `record render` and
  `record import` on an expired record name `record extend`; the top-level usage names
  `record init`'s flags; `wrap` adds no empty line at width 1; `record status` names the record
  in its import hint.
- Install: the Hermes hook reader refuses a flow-mapping list item it cannot read; an uninstall
  on a drifted JSON hooks file writes only when removing Symphron's entries changed it and keeps
  empty lists, objects and matcher groups; `hooks: null` is refused; apply computes its write
  from the bytes it backs up; a declared entry with extra keys is stale; a non-directory install
  state folder is reported; an absent reply-form block reports both hashes; a broken allowlist
  symlink is unreadable; an uninstall removes a folder it created; a failed apply keeps the
  original error; shell words before a command name it.
- Record: `append` skips entries of another kind; importing a body with no items creates the
  items ledger, and a failed first import leaves nothing that blocks a retry; the destination
  mark is written in one step and an unreadable mark is a fault; destinations are listed oldest
  first by time; the body backup is owner-only; `item show` prints the item when the agreement
  ledger cannot be read; an empty `--agent` or `--session` is refused; `record status` names
  rows behind a stopped update and binds same-timestamp restatements to the right one.
- Extraction: control offers in unshown assistant records are ignored; client versions are
  counted on every record kind that carries one; Codex continued reads detect message and
  completed-item id collisions; a non-object origin stops; a Hermes text part without a string
  text is counted as not text; Codex records the turn clue for every message kind; a plain-text
  question written again after a read is not logged again; a Hermes control row without
  responses counts nothing; a Hermes user row without a message uid stops; an empty content list
  is not a prompt.
- View and delivery: a prompt path with a NUL byte is skipped; an indented grammar field after
  an open field is read as its own field; a held file with a non-string prompt is dropped; a
  running status without a readable start time reports that it cannot be read.

## [0.10.4] - 2026-12-26

### Changed

- The guides say a path named in the prompt that ends in `:line` or `:line:column` selects the
  items for the file without that suffix, as 0.10.3 already did.

### Fixed

- `symphron install`: a hook entry that is not an object with a string `command` now makes the
  plan and the check report the file unreadable and an apply refuse to write it. Before, the
  entry was skipped: the plan reported the file present, and an apply wrote the Symphron entries
  beside the broken one.

## [0.10.3] - 2026-12-25

### Changed

- The guides state that Symphron's installer owns the `symphron-record` and `symphron-closeout`
  skill folders it writes into each agent's skills folder: no skills manager or other tool
  deploys, duplicates or edits them.

### Fixed

- Codex: a message that was stored under its completed item's id could be stored a second time
  under its own record's id. A message now carries its own record's id, and one already stored
  under the completed item's id is recognised as the same message; a difference of evidence alone
  no longer makes a message new.
- `symphron record import` and `record init` put the body back in step with the items ledger when
  a failure follows the first append; a failure before it writes nothing.
- A prompt that names a file with its line or column (`src/app.py:42`) now selects the items that
  apply to that file, as `src/app.py` does.
- `symphron install`: an event that holds a second Symphron hook entry beside the declared one is
  reported stale by the plan and the check, and an apply leaves exactly one; before, the event was
  reported present and the client ran the hook twice.

## [0.10.2] - 2026-12-24

### Added

- `symphron install --apply` writes two skills into each present agent's skills folder,
  `symphron-record` and `symphron-closeout`, each a `SKILL.md` with the text of the running
  command: one for recording an instruction with the agent's reading, one for closing out work
  against the record. `--check` compares each installed copy with the command's text, and
  `--uninstall` restores or removes what the run wrote.

### Fixed

- Claude Code: a session record that holds a turn the client started itself
  (`origin.kind` = `auto-continuation`) is read again. Before, the update stopped at that record,
  and nothing after it was stored.

## [0.10.1] - 2026-12-24

### Changed

- After the upgrade, each session of Claude Code that goes on is read once more from its start, to learn which
  questions were answered. Nothing is stored twice. A session of more than a gigabyte takes the ends of a few
  turns, and what is said meanwhile is stored after that.

### Fixed

- Claude Code: a message is no longer taken for the answer to a question that it did not answer. A history
  that the client writes into a session's record again no longer opens its questions again, so a later "Yes"
  cannot approve what was refused; and a message sent before a question was asked does not answer it.
- Claude Code: a session's record that holds a part of its history twice no longer stops the update.
- When two records would serve one session, the one that names it does. Before, the hook told a fault there
  and served neither. The other record stops reading that session once its id is named.
- `symphron install --check` says to trust a new entry in a folder that Codex already trusts.

## [0.10.0] - 2026-12-23

### Added

- A record can serve your private Hermes chats on WeChat and WeCom, which have no directory:
  `chats = ["<source>:<chat id>"]` in `config.toml`. The agent there is shown only the items that apply
  everywhere, and what is typed there is stored. `symphron install --check` lists the chats that no record
  serves.

### Fixed

- What you typed in a turn that ended in an error or that you interrupted is stored at once, and no longer
  only when the conversation goes on: Claude Code's `StopFailure` and `Interrupt`, Codex's `Interrupt` and
  Hermes's `on_session_end` run the update too. Run `symphron install --apply` after upgrading; Codex and
  Hermes ask you once to trust the new entry.
- The mark that a client writes when you interrupt a turn is no message: Codex's could keep a whole
  conversation out, Claude Code's was stored as a pending word.
- A message sent right after an interruption no longer brings the line that an update has not finished.
- Hermes: a configuration that cannot be used is told without its path and its content;
  `symphron install --check` shows the fault.

## [0.9.0] - 2026-12-23

### Added

- `symphron item show --record NAME --id ID` prints one item in full, with the times of its words, the
  state of its reading and the words that were not found among the stored messages. The projection's
  header names the command.

### Changed

- Projection: each item is one line under its level, with the person's words between `「` and `」` and the
  agent's reading after `→`. "Basis" and "To confirm" are gone; the header says once what may be acted
  on. Before the arrow stand the marks: `unverified` for words not found among the stored messages,
  `(deferred)` for an item put off, and `(confirmed)`, `(awaiting answer)` or `(not contradicted)` for a
  reading that is one of these.
- Projection: words too short to tell what they mean keep their reading, and readings of other items
  are given up before any item is left out. The notes on when and where words were said, the body's
  hash and links to items that are not shown are no longer delivered; the header says that the lines are
  not in order of time and how to look an item up.
- Projection: a prompt that names a directory above the session's own, such as the folder of all projects,
  no longer brings the items of every project in it.
- A message without a destination is listed once until the next projection, with the agent and the
  session filled into the command.
- The time of a ledger update is stated only when something is wrong, and the message to the person
  appears only when items did not fit.

### Fixed

- Claude Code: a message that arrives while a turn still runs no longer brings the line that words are
  not stored. The end of a turn is read from the session's record.
- Hermes 1.0: a conversation is served by its own directory, which is read from Hermes's session store.
  The hook was given the directory of Hermes's gateway, so conversations of a record with a scope
  received no projection and nothing said in them was stored. What was said in one before is stored at
  the end of its next turn. A conversation for which Hermes states no directory, as on a messaging
  channel or after `/new` in the terminal, is served only by a record that names its session and
  declares no scope; otherwise its first turn says so.
- Three forms that clients write no longer keep a whole conversation out: Hermes's injected notices and
  its row of a message that the safety filter refused, which is kept; Hermes's sub-agent sessions; and
  Codex's notice of a sub-agent.
- An item that was put off, or taken up again, is told to the sessions that hold it.
- A changed note on when words were said no longer sends the item again.

## [0.8.0] - 2026-12-23

### Changed

- Claude Code and Codex receive the projection on the first prompt of a session and after a resume, a
  clear (Claude Code), a compaction or a fork, no longer on every prompt. A later prompt adds only
  trouble with the ledgers (an update that failed, did not finish or never ran, or a change in what is
  left to read), the session's own messages without a destination, and the items that are new to the
  session, changed, or no longer in force there. When the items do not fit the budget it brings the
  projection again; with nothing new it adds nothing. Hermes, which does not keep a hook's text, still
  receives the projection on every turn.
- If you take a conversation back to an earlier point in the same session, resume it to have the
  projection sent again: the agent loses what was sent after that point, and no hook is told.
- What each session was told is kept under `held/` beside the configuration, as a digest of each item
  and not its text.
- Projection: over its budget it gives up decisions first, then goals, tasks and constraints, and the
  older item before the newer. Decisions were never cut, so open tasks were left out first.
- Projection: of the messages without a destination it quotes only those typed in the same session and
  counts the others, so in a record that spans projects this section shows no words typed elsewhere.
- Install: Claude Code's session-start entry answers `clear` too; run `symphron install --apply` after
  upgrading. Codex's entries do not change.
- Delivery log: each entry states its `kind`, `projection` or `changes`.

## [0.7.1] - 2026-12-23

### Fixed

- Claude Code: an answer to a multi-select question, which the client records as a list, is stored as
  one reply with its choices joined by `; `. Such an answer kept everything after the conversation's
  last update out of the ledgers; the conversation is read on from there at its next update.
- Destinations: the acknowledgement rule drops whitespace and punctuation before it compares a
  message with the word list in `conventions.toml`, so `继续推进。` is decided as `继续推进` is;
  the rule version is 2.
- Items: `symphron record render` keeps a body that differs from the ledger's text beside the
  ledgers as `body.replaced-<hash>.md` before it replaces it, and prints the path (`kept` with
  `--json`); a hand edit was discarded without a word.
- Claude Code: the hook fits the projection into the 10,000 characters that the client puts in
  front of the model, whatever budget the record declares; a longer one reached the model as a
  preview of its first lines while the delivery log counted nothing as cut. Decisions and questions
  are never cut; when they alone exceed the limit, the header says so.

### Changed

- Projection: the header says that the body is generated and that an item is changed only with
  `symphron item`.

## [0.7.0] - 2026-12-21

### Added

- Destinations: each record keeps `destinations.jsonl`; `symphron destination set` records where
  one of the person's own typed messages went (an item, or no destination with a reason code),
  and `symphron destination list` lists the own typed messages still without one, oldest first;
  at the end of a turn each client's hook marks obvious acknowledgements by the rule in
  `conventions.toml`; the projection lists own typed messages with no destination, and
  `record status` counts them.
- Items ledger: each record keeps its items in `items.jsonl`, one versioned entry per change;
  `symphron item add|change|read|state|withdraw|split` validate the whole change before
  appending; the Markdown body is generated from the ledger after every write, and a hand edit
  stops the next command; `record init` imports an existing body once and
  `symphron record import --record NAME` imports a record declared earlier.
- Applicability: an item may state where it applies (`item add` and `item change` take
  `--applies PATTERN` and `--everywhere`); the projection keeps the items that apply
  everywhere, cover the session's directory or meet a path named in the prompt, and names the
  count left out; `symphron item list --record NAME` lists each item with where it applies.
- Convention: `symphron convention` prints the agent convention generated from the conventions
  data; `install --reply-form PATH` writes the person's reply form followed by that convention
  in one marked block, and `install --check` compares blocks and a named output style with that
  text.
- Screen surface: every command writes one result value as a human frame or, with `--json`, as
  a JSON document (two-space indent, header `schema_version`, `ok`, `state`, `command`, then
  the command's own keys, or a `problem` object on a refusal); `--version` and `convention`
  keep their text and add a document carrying `version` or `text`; diagnostics go to standard
  error through `logging` (`LOG_FORMAT=human|json`).

### Changed

- A restatement without a marker binds by its text to the one entry whose latest reading has
  that text; a text that fits two entries binds none and is listed as unresolved in
  `record status`; the projection shows the computed state of every item.
- A Claude Code record holding a host-injected message with origin kind `unclassified` is
  read, with that message counted as not the person's own words, instead of refusing the whole
  record.
- The generated body writes an item's fields in one fixed order (`Words`, `Reading`,
  `Relations`, `Applies to`, then the other labels in label order), so the body a command
  writes equals the text generated from the ledger.
- **BREAKING** for scripts and people reading the old text: command output has a new human
  frame (`<command>: <state>` first, aligned labelled fields, wrapped values on a terminal);
  a refusal is written to standard output with a non-zero exit status instead of standard
  error; the `install --check --json` report names the installed executable under `symphron`
  instead of `command`, and every JSON document carries `state` after `ok`. Scripts read
  `--json`.

### Removed

- The judge sidecar, the proposals ledger and commands, the review cards, and `[judge]`
  configuration; existing `proposals.jsonl` and `reviews.jsonl` files stay on disk and are no
  longer read.

## [0.6.2] - 2026-12-19

### Changed

- The guides state the supported platforms: macOS on Apple silicon and Linux on x64 and arm64;
  other platforms, Windows included, are not supported.
- The README and both guide indexes name the section on reading proposals from a judge sidecar.
- The repository toolchain pins the OpenSpec validator that `mise run check` calls, at 2.4.1, so
  a clean machine takes it from the lock instead of from whatever is on `PATH`.

## [0.6.1] - 2026-12-18

### Fixed

- Records: a record table followed by any other table is no longer lost when `record extend`
  writes; expired records no longer reserve their ids while `record init` still refuses ids a
  record in force lists; `record extend` accepts today; a `~user` path in the configuration, a
  body, a scope or a judge command faults with a clear message; `record init` reports an
  unreadable body before creating ledgers; a Plan id matches only as a whole token; `record
status` reads the delivery log once.
- Install: Hermes hook items are edited whole, keeping their comments, quoted event keys and
  reordered `command:` lines, and removal drops the trailing comments an item owns; uninstall
  drops a hook group that held only Symphron's entry; a rollback keeps the run directory and its
  backups until the restore succeeds; a created-and-gone file reports `restored` and releases its
  run; the check tells missing, unreadable and broken carriers apart and reports unreleased runs
  by name; unread trust results no longer trigger waiting-fix hints.
- Extraction: a Codex reading place pairs completed items with their messages by text
  fingerprint across reads, so a copied or stale record no longer blocks or loses a message;
  Hermes reads stream under their deadline, chunk long session chains within the bind-variable
  limit and share one database snapshot; a form call keeps its question when its answer arrives;
  a run of question marks is one sentence piece; the record view keeps closing punctuation with
  its sentence and does not trim a reading's hash on trailing whitespace.
- Ledger state: a secret whose match crosses the join of two batched texts is redacted in both,
  and a scan report that is malformed or places no secret stops the store; a ledger append trusts
  its earlier committed read only while the head file pins it; the latest answer to an approval
  question decides, a refusal shows approval not granted, and a void or corrected version is not
  promoted to not contradicted while answers wait or a typed rejection follows its restatement;
  English answers match case-insensitively; indented section headings and fields are read from
  the body; a shared body quote still counts for the contained accepted message; Ctrl-C during
  re-judging ends it without a traceback; the top-level usage names the forms the parser takes;
  the Hermes update reports how many rows it left unread.

### Changed

- The guides state where the configuration lives (`~/.config/symphron/`, or the folder
  `SYMPHRON_HOME` names), the worked case's snippet shows its `[[record]]` table, the Chinese
  stats sentence counts its groups truthfully, and the repository's language rule names the
  Chinese guides as its standing exception.

## [0.6.0] - 2026-12-17

### Fixed

- Secrets no longer leave in clear: the judge reads the stored words entry (its redacted text,
  hash and question) and redacts the previous agent turn before sending it; a control reply's
  question is scanned with its text; the scanner runs with a configuration packaged with the
  product from a private empty directory, ignores allow comments, and applies every secret any
  batch of a store reports to every text it scanned.
- A stored redacted message or question stored again is matched through its redaction marks and
  not scanned again, so a re-store no longer stops with `RewrittenWords`. Two answers of one form
  whose questions redact to the same text are stored and judged separately, and a control answer
  binds the question shown when the two ledgers redacted it differently.
- A Codex reading place keeps a completed item's identifier and time only, so no cursor holds
  raw message text, also when the log has not grown since the place was written. The scanner
  floor is gitleaks 8.30.1.
- A text block holding many reminder blocks followed by typed words is matched in time linear in
  the number of blocks instead of backtracking, so one message no longer stalls the update.
- A Codex message mentioning the question-control wrapper tag inside other text is returned as
  the person's text instead of stopping every later read of the log.
- Records whose names or ledgers folders differ only in letter case are refused, and a path that
  exists takes the letter case the disk spells it with, so a scope typed in another case matches
  the directory the hook reports.
- The turn-end judge takes the session's latest own or control message from the words ledger: a
  message stored by another session's turn end is judged at its own session's Stop, and a message
  that already has a proposal entry no longer runs the sidecar again.
- The judge's context finds a message stored from an attachment record by its record id alone,
  and stops with no context when the update's deadline passes instead of reading on.
- A judge answer whose `kind` is not a string is stored as an abstention instead of failing the
  proposal.
- A form answer that is not a string stops the extraction with `UnknownFormat` naming the record
  instead of storing its Python text as the person's words; text answers are stored as typed.
- A failed install rollback keeps the run directory and its `before-*` backups in place until the
  restore succeeds, and its fault names the paths that could not be restored.
- `install --check` names another tool's hook entry by the program it runs, read with the shell's
  quoting rules, and otherwise by the variable name its first word sets or `a command`; it no
  longer prints a token's value, the later words of a quoted path, a word of an unparsable
  quoted value, or a shell expression.
- `record init` and `record extend` keep a `config.toml` kept as a symbolic link and write the
  file it points to, and keep the file's permission bits; before, they replaced the link with a
  regular copy. A configuration the product creates is readable only by its owner.
- `record status` reports a record whose session status is nested too deep to parse instead of
  stopping with a traceback; every JSON text the product reads now goes through the one bounded
  reader.
- A judge that fails in a way its own handling does not catch is recorded as the proposal's
  failure, and the update whose ledgers it follows stays successful.
- The delivery log `deliveries.jsonl` is created readable only by its owner.
- A Claude Code session record whose last line was rewritten in place at the same length is read
  again from its start at the next turn's end, instead of being taken as unchanged.
- A configured record path holding a NUL byte is reported as a configuration fault, and a payload
  working directory holding one names no directory, instead of raising `ValueError`.
- A projection one character over its budget now cuts a cuttable item to fit instead of being
  marked over budget, because the budget estimate counts the whole frame it renders.
- The adoption note `declared.json` is replaced in one step, so a failed write keeps the previous
  note.
- A judge proposal that cannot be stored (a busy or unwritable `proposals.jsonl`) is now written
  into the session status, by the same write as the update's outcome, and stated by the next
  projection of that session, with the reason; a message whose proposal is already stored keeps
  that entry and is not a failure.
- The JSON depth check in `reading.loads` matches whole strings, so escaped quotes, brackets after
  an unterminated string and a trailing backslash no longer miscount.
- A judge sidecar that passes its time limit now takes its process group with it: the sidecar
  runs in its own session and the whole group is killed at the deadline.
- A failed projection no longer writes a line to `deliveries.jsonl`; the log records only
  deliveries, and its entries no longer carry an `ok` key.
- `record init` checks the complete configuration it would write before writing anything: a name
  whose ledgers folder another record already names is refused with both records named, leaving
  `config.toml` and the existing adoption note unchanged; a session or conversation a record in
  force serves is refused even when the new record has already ended.
- The words and question stores refuse an entry the state computation refuses (a time without a
  zone, a missing field, a wrong hash) with `StateFault` before writing any line.
- `install`, `install --check` and `install --apply` report a hook event that is not a list as a
  fault instead of raising `TypeError`; an apply that fails part-way restores every file of the
  run on any exception; an uninstall reports a malformed manifest or a failing item and goes on
  with the others.
- Fitting the projection to its budget is linear in the number of items: each item's line weight
  stays in a running total and cut items are tracked by id, so a body of three thousand items
  projects in about a tenth of a second instead of over a second.
- `record extend` refuses `--body`, `proposals review` refuses `--stats` and `--accepted`, and
  `install` refuses `--output-style` outside `--check` and `--reply-form` with `--uninstall`,
  with the usage and exit status 2 instead of ignoring the flag.

### Changed

- A prompt projection reads `words.jsonl` once instead of three times, and the turn-end
  `store_words` reuses its committed read while the ledger head still pins it.
- A judged Claude Code turn end reads `words.jsonl` and `questions.jsonl` once each: the stores
  hand the judge's restatement lookup the entries they hold, and storing questions reuses its own
  committed read.
- The criteria files under `src/symphron/criteria` are parsed once per process.
- Every file the product writes whole (configuration, adoption note, ledger heads, status,
  cursors, places, and the install's files) goes through one writer that syncs the new bytes to
  disk before it replaces the old.
- `symphron proposals` reuses `review.words_by_identity` for its message texts.
- The guide states that confirming a reading works only in Claude Code; in Codex and Hermes
  an answer is stored as words and binds no reading.

### Removed

- The stale Codex delivery-check plugin (`adapters/codex`, `.agents/plugins/marketplace.json`) and
  its test; `adapters` is no longer a coverage source.
- The old Claude Code plugin (`adapters/claude-code`) and its tests; the installer's hook entries
  are the only registration.

## [0.5.0] - 2026-12-16

### Added

- A judge sidecar at the end of a Claude Code turn: when `config.toml` names one with the optional
  `[judge]` table (`command`, `args`, `timeout_seconds`), the hook judges the latest message the
  person sent after the ledgers are updated and appends the answer, or an abstention naming the
  reason, to `proposals.jsonl` beside the ledgers; the ledgers and the body are not changed. The
  previous agent turn handed to the judge is read from the end of the session record, so the time
  it takes does not grow with the session.
  `symphron proposals [--record NAME] [--limit N]` prints the stored proposals as cards,
  abstention lines and the count of unrelated answers.
- `symphron proposals review [--record NAME]` answers the cards in the terminal, one at a time,
  and appends each verdict to `reviews.jsonl`; before the cards it judges again each abstention
  for a reason on `[judge] retry_reasons` (the deadline reached, the model not loaded) with
  `[judge] review_timeout_seconds`. `symphron proposals --stats` prints the review measures and
  `symphron proposals --accepted` lists accepted cards the body does not quote yet; while any
  wait, the projection carries one line with their count.
- `symphron record status` lists each item in force that lacks a field its level requires (a goal
  or task its Carrier or Plan, a constraint its Held by, a question its Answered by), one line per
  item, or says there is none. The fields are declared in the body conventions; a value that begins
  with `none` counts as present. A defect is reported, and delivery is unchanged.

### Changed

- A ledger update's work now grows with the turn rather than with the session. Texts to redact are
  scanned in batches of `[redaction] batch_texts` (32) instead of one scanner run each, a Codex log
  is read from where the last update stopped (the place kept under `cursors/codex/` beside the
  ledgers), and a Hermes store is read from the last row read of the session (under
  `cursors/hermes/`). A first update after upgrading reads the record again from its start.
- `symphron record status` states the time of the last ledger update and of the last delivery in
  the host's local time with its UTC offset, as the projection does; `record extend` and
  `install --check --json` show the same form, and the status files and the delivery log keep UTC.
- The version is written once, in `VERSION`: `pyproject.toml` declares it dynamic and takes it from
  there, and `uv.lock` no longer records it, so a release changes `VERSION` and this file only.

### Fixed

- A Claude Code plugin's slash command, and the text the client puts in front of it, are kept as
  text the person did not write. Since client 2.1.345 marks them as a plugin's, an update met them
  as an unknown origin and stopped on every turn; an origin the criteria do not name still stops it.

## [0.4.0] - 2026-12-14

### Added

- `symphron --version` prints the version of the installed release, as its package metadata
  states, and the guide's install step ends with it; run from a tree that is not installed, it says
  the version is unknown and exits 1.
- `symphron record init`: declares a record from a Markdown body the person keeps, names the
  directories it is in force in (`--scope`, repeatable) and its end date, writes the configuration,
  keeps the body's hash beside the ledgers, and never moves, copies or edits the body.
  `symphron record status` reports each record's body and both hashes, its items by state, its last
  ledger update, its last delivery and its expiry.
- A record is in force in a place: the three delivery hooks serve a session whose working directory
  lies inside the record's scope, and `sessions`, when given, narrows the served set instead of
  being required. A session started where no record reaches gets one line naming the directory and
  the check command.
- `install --check` reports every record through `record status`'s computation, names the entries
  other tools hold at each lifecycle event without changing them, reports a machine that holds
  entries and no record as a fault naming `record init`, and with `--reply-form` and
  `--output-style` compares each carrier's block with its source, reporting a difference with both
  hashes and an unnamed output style as not verified. A `config.toml` it cannot read is printed
  with its fault instead of ending the check.
- The guide states, in English and Chinese, how a record is declared and what practice an agent
  follows with it: one instruction per item, when a reading is restated, and reading the item
  rather than its projection line before an action the item allows.
- A guide and a worked case, in English and Chinese, under `docs/`: what Symphron solves, how to
  install it from a release tag, write a record, confirm or correct a reading, measure the effect and
  uninstall, and one invented instruction followed through a correction, a compaction and a switch
  of agent. The README links them in place of its own install steps.
- `record status` names the last delivery's size and the sessions whose ledgers carry the record,
  and an expired record names the one command that extends it.
- A record's `conversations` list conversation ids. A Claude Code session is served when the desktop
  app states, in `CLAUDE_CODE_HOST_SESSION_ID`, a conversation id the record lists, so a
  conversation the app continues under a new session id keeps its record. A Claude Code client that
  another client's process started, such as a hook's `claude --print`, inherits that id and is not
  served through it; the hook reads the client process's environment, on macOS, to tell.
- `record init` takes `--session` and `--conversation`, each repeatable, and `--budget`; a record
  needs a scope, a session or a conversation, and a session or conversation another record in force
  serves is refused before anything is written.

### Changed

- The Claude Code end-of-turn update reads each session record once, from where the previous update
  stopped, and takes the words and the question log from the same pass; it keeps its place per
  record under the ledgers' `cursors/`. It then reads the other session records the record names,
  and those it has read before that have grown. A pass stops reading at half its limit and moves its
  place only past what is stored; the status and the projection's first line say how many bytes are
  still to be read and which named sessions have no record. A session record that cannot be read
  is named in the status and the others are still read; a question already stored is not scanned
  again. Before, each turn read the whole record three times, which took 28 to 53 seconds on
  records of 570 and 704 MB.
- The hook timeout is declared once, in `conventions.toml`: 15 seconds, of which 5 are kept for
  starting and answering, so the update's limit is 10. The installer writes it into every entry and
  the Claude Code plugin carries it; before, the plugin gave 10 seconds to a prompt and 60 to the end
  of a turn, the installer 15, and the update stopped at 40.
- One module, `record/config.py`, reads `config.toml` and answers which record serves a session and
  whether a directory lies in one's scope; the three hooks, `record status` and `install --check`
  all call it. A directory reached through a symbolic link is the directory it points at, and a
  record past its end date still holds the scope it declared, so a session started there is not
  told that no record covers it. Hermes receives the line for a directory no record covers at its
  first `pre_llm_call`, where the client says so, since it has no session-start hook.
- `install --check` reports a reply-form or output-style file it cannot read as not verified rather
  than failing the check.
- `README.md` names the public repository only: the sentence giving the organization's GitLab
  location is gone, since a public reader cannot open it and the publication declaration already
  names that peer.
- The projection says when it was made, in the host's local time with its UTC offset, and on a
  prompt that the turn's message arrived then; the ledger status line states its time in the same
  form. The ledgers, the status files and the delivery log keep their times in UTC, and
  `symphron record status` still prints the last update in UTC.

### Fixed

- A secret scan that the update's deadline cuts short ends the store with what was scanned, as the
  deadline intends; before, the scanner's timeout was reported as the scanner not finishing, and the
  update failed without storing the messages it had scanned.
- Buttons whose call was refused before it ran answer nothing: a message equal to one of their labels
  is the person's own words. An MCP server's refusal of a call's arguments ("Input validation
  error") is recognised as a refusal, and a refused call whose options are not objects no longer
  stops the read.

## [0.3.0] - 2026-12-10

### Added

- The Codex delivery: a hook entry, `symphron hook codex`, puts the record's projection in front of
  the model when a session resumes or compacts and at every prompt, and updates the ledgers from the
  session's transcript at the end of each turn; it never blocks a turn or hides a failure.
- The Hermes delivery: a hook entry, `symphron hook hermes`, does the same through Hermes's
  `pre_llm_call` and `post_llm_call` shell hooks, reading the session's own store.
- `symphron install`: a read-only plan by default, `--apply`, `--uninstall` and `--check` for every
  agent's entries and for the reply-form block in Codex's `AGENTS.md` and Hermes's `SOUL.md`. It
  records each file's bytes before writing, restores them if a run fails part-way, and writes
  Hermes's entries by editing only its `hooks:` block.
- `--check` reports whether Codex has trusted and Hermes has approved each entry, names the step to
  take where one waits on the person, prints the records folder it read, and says that Hermes's
  hooks run in its gateway, whose environment selects that folder.

### Changed

- The supported Python is now `>=3.14,<3.15`; `0.2.0` admitted `>=3.12`. On 3.12 or 3.13, stay on
  `0.2.0`.
- A Codex session that had a scheduled automation run is read: the prompt the scheduler hands the
  model is left out as injected content instead of stopping the extraction.
- The README and `pyproject.toml` carry one description of the project, and the README points to
  this file for releases.

## [0.2.0] - 2026-12-08

### Added

- The record body: the Markdown list read by its grammar, so the person or an agent edits the body
  and the program keeps each item's reading as a version.
- The agreement state of every stored reading, computed from the words ledger, the question log and
  the readings ledger, with the evidence of each confirmation, correction and approval.
- The projection: the record shown to an agent in two columns within a character budget, a quote
  counted as the person's words only where it is a verbatim part of a stored message, and the levels
  the conventions mark as never cut never cut.
- The Claude Code delivery: a plugin whose end-of-turn hook updates the ledgers and whose prompt hook
  puts the projection in front of the session; a failure is shown in place of the projection and
  never blocks a turn.

### Changed

- Storing words scans only messages not stored yet, and stored ones that held a secret, so an
  end-of-turn update fits inside a hook's timeout.

## [0.1.0] - 2026-12-07

### Added

- Claude Code session extraction: each message with the evidence of who sent it, including the question a control option belongs to, steers and branch copies.
- Codex session extraction: each message with the evidence of who sent it.
- Hermes session extraction: the person's questions, steers and branch copies, with the question a button reply belongs to.
- A client version outside the checked list is counted, and the run continues.
- The Codex delivery check: an installed plugin reports the lifecycle event that ran, only in directories the person enabled, and never blocks a turn.
- The record's append-only ledgers: the person's words and the questions they were shown, with any change visible, and redaction before storage.
