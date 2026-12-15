## Why

An update over a session record does work that grows with the whole record, not with what is new.
Measured on this host on 2026-12-15: one gitleaks run costs about 0.076 s, almost all of it process
start, so the first read of a session with 500 messages spends about 38 s in the scanner against an
update limit of 10 s, and every turn until that history is in reports the limit. The Codex and
Hermes hooks parse their whole session record on every turn; 20 MB of Codex JSONL parses in about
0.08 s, so a 100 MB rollout costs about 0.4 s per turn on lines already read.

## What Changes

- Storing words sends the scanner one batch of texts per run, 32 by default and declared in the
  conventions, instead of one text per run, and replaces each text's secrets as it does now. The
  deadline is checked between batches, so a first read that runs long still stores what it scanned.
- The Codex hook reads its rollout from where the last update stopped: the byte after the last whole
  line, that line's length and hash, and the state the extraction carries across runs (thread, fork
  parent, turn triggers, messages handed to the model and not yet classified, completed items not yet
  matched, ids seen). A rewritten record is read from its start.
- The Hermes hook reads the session's rows stored since the last update, with the copies of those
  messages the session's branch ancestors hold, and returns a message only when its returned copy is
  one of the new rows. Rows change in place (`active`, `compacted`, `observed`), which says which
  stored copy stands and not what a message says, so a changed row is not read again.
- `install.plan` loses the `state` parameter nothing read, and its callers stop passing it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the scanner reads a batch of texts per run; a text's replacement and count are unchanged.
- `extraction`: a session record is read from where the previous read stopped, with the state the
  pairing needs carried in the cursor; a record rewritten since is read from its start.
- `delivery`: the Codex and Hermes hooks read from where the previous update stopped and keep the
  place only past what was stored.

## Impact

`record.py` gains the batch loop and `conventions.toml` a `batch_texts` value; `extract_codex.py` and
`extract_hermes.py` gain a cursor and a read that continues from it, and `hook.py` stores it beside
the ledgers as the Claude Code cursor is stored. `install.plan` and its callers lose one argument.
`CHANGELOG.md` states the change under `Unreleased`.
No new dependency, and Claude Code's reading is unchanged.

Out of scope: scanning the texts of several records in one scanner run, parallel reads, and any
change to how a message is classified.
