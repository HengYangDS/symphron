## Context

The Claude Code hook's `Stop` event already reads the session transcript from where the last
update stopped and stores what is new in `words.jsonl` and `questions.jsonl`
(`src/symphron/delivery/hook.py`, `_claude_code_work`). The hook's budget is
`[hook] timeout_seconds - allowance_seconds` (15 - 5 = 10 seconds). The record's conventions
live in `src/symphron/conventions.toml`; the person's configuration in `config.toml` holds the
`[[record]]` tables.

The judge sidecar is an external command in another repository (`local-models`,
`bench/symphron/symphron_judge.py`). It reads one JSON object on standard input and writes one
JSON object on standard output, per the interface contract of 2026-12-14. Symphron holds no judge
code and must stay standard-library only.

## Goals / Non-Goals

**Goals:**

- One proposal per `Stop` for the latest message the person sent (typed or a control reply) in
  the session being stopped, produced beside the ledgers without touching them.
- The sidecar is configured, never hard-coded; without configuration the hook behaves as before.
- An answer about agreement (`confirm`, `reject`, `no_change`) is kept only when the record's own
  agree lists and the last restatement support it; otherwise it becomes an abstention.
- Every failure (missing command, non-zero exit, bad output, deadline) becomes an abstention
  entry with a reason and never blocks the turn.
- `symphron proposals` prints the stored proposals as a list a person can read.

**Non-Goals:**

- Applying a proposal to the body or the ledgers; accepting, editing or rejecting a card.
- Sending record items for a possible correction: the contract allows items only when the message
  may be a correction, which would need a first pass the contract does not define; items stay
  empty and a `correction` answer abstains for lack of a target.
- Judging Codex or Hermes turns, or relayed and pending messages.
- Backfilling `answered_question` from the question log.

## Decisions

### 1. Configuration: a top-level `[judge]` table

`config.toml` gains an optional table, read by `record/config.py` (the one owner of the file):

```toml
[judge]
command = "/absolute/path/to/symphron_judge.py"
args = ["--timeout", "8"]   # optional
timeout_seconds = 8         # optional; default from conventions.toml
```

`command` is one absolute path to an executable; `args` is a list of strings; `timeout_seconds`
is a positive number, capped by the hook's remaining budget at call time. A malformed `[judge]`
is a fault only for judging: the hook still updates the ledgers and records an abstention naming
the fault.

### 2. Where and when the judge runs

In `handle`, on `Stop`, after the ledgers are updated. `_claude_code_work` returns the messages
each read found for the served session, and `_update` passes them back to the caller; the hook
keeps the ones whose source is `own` or `control` and judges the last. (The messages the read
found, not the count `store_words` reports as added: that count also holds entries already in the
ledger, so slicing by it could name a message the person did not just send.) The update's deadline
is fixed once, before the update runs, and the judge shares it: the sidecar's own
`timeout_seconds` and the time left to that deadline, whichever is smaller. If no time is left,
an abstention is recorded with the reason. The hook runs the sidecar with `subprocess.run` (input
as UTF-8 JSON, captured output, that limit as its timeout).

A payload that cannot be built is stored as an abstention too (`input cannot be built (...)`),
so no error in building the input can reach the hook's caller.

### 3. Input built from the contract

- `message`: `text`, `agent` (`claude-code`), `session`, `record_id`, `time`, `origin_class`
  (`own` for `own`, `control_reply` for `control`), `control`, `question`, `evidence`.
- `context.previous_agent_message`: the last assistant turn before this message in the
  transcript: its shown text blocks and the questions of control calls (`AskUserQuestion` and
  `wrap_up`), joined and cut to `[judge] context_limit` characters (`conventions.toml`, 4000),
  skipping records the criteria mark as unshown (flags, synthetic model). A transcript that
  cannot be opened gives no previous message and no failure. `context.answered_question` is the message's own `question` field for
  a control reply, absent otherwise.
- `record.items` is always empty (see Non-Goals). `record.last_restated` is the last restatement
  in this session that names a stored reading version: `entry`, `version`, and `messages_ago`
  (the count of the person's own messages in this session after it).
- `conventions`: `marker`, `reading_limit`, `restatement_phrases` and `agreement` (`confirm`,
  `reject`, `no_change`) read from `conventions.toml`; the agree lists are the
  `*_answers` lists.

### 4. Storage: `proposals.jsonl` beside the ledgers

One entry per judged message, appended with the ledger's own `append` under its lock, keyed by
agent, session, message id, time and question so a repeated `Stop` does not store it twice. The
entry holds `kind: "proposal"`, the message's identity and hash, `record`, `at`, and the sidecar
answer (`kind`, `target`, `reading`, `language`, `confidence`, `evidence_span`, `abstain_reason`,
and `answers` when present). The message text is not copied: it stays in `words.jsonl`.

### 5. Agreement is checked against the record, not the sidecar

The sidecar matches agreement deterministically, but the hook checks again before storing: a
`confirm`, `reject` or `no_change` answer is kept only when `last_restated` exists and the
message's whole text, normalized (whitespace collapsed, trailing sentence punctuation dropped),
equals an entry of the matching agree list. Otherwise it becomes `ambiguous` with the reason
that the agreement is not on the record's evidence. An `ambiguous` answer, with its reason, is
stored as it is.

### 6. Listing: `symphron proposals`

`symphron proposals [--record NAME] [--limit N]` reads the `proposals.jsonl` of each record in
force (or the named one) and the record's `words.jsonl` for the message text, and prints one
card per proposal kind (goal, constraint, decision, task, question, correction), one line per
abstention with its reason, and a count for `unrelated`. It reads only.

## Risks / Trade-offs

- A turn with several person messages is judged once, on the latest; earlier ones in that turn
  get no proposal. The sidecar judges one message per call and the hook's budget holds one call.
- `correction` never gets a target because items are empty; it always abstains. Retrieval for a
  possible correction needs a first-pass signal the contract does not define yet.
- Reading the transcript for the previous agent turn linearly is proportional to the transcript's
  size; session transcripts are a few megabytes at most and the read stops at the message.
- The sidecar takes up to 8 seconds inside a hook allowed 15, so the agent waits when it is
  configured. The update's deadline bounds the wait, and the abstention path keeps the hook
  within the client's timeout.
- A proposal records the person's possibly secret-bearing message identity, not its text; the
  text in `words.jsonl` is already redacted.
