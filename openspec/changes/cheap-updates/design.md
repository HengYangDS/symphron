## Context

An update runs at the end of a turn with a fixed budget (the hook's timeout less an allowance, 10 s
with the shipped values). Three kinds of work in it grew with the record rather than with the turn:
one scanner process per text, one parse of the whole Codex rollout, and one read of every Hermes
row. Each becomes a real cost at a size a person reaches (a long session, a first read of an old
one).

`redact_texts` started a gitleaks process per text: about 0.076 s each, so 500 texts take 38 s
against a 10 s budget. `extract_codex` parsed the whole rollout on every read, though the pairing
state it builds is small and can be kept. `extract_hermes` read every row of the session on every
read, though only rows past the last one read are new.

## Goals / Non-Goals

**Goals:**

- Each of the three costs is fixed where it is paid, and no result changes: the same texts are
  redacted, the same messages are classified, the same messages are returned.
- An update's work follows the turn, not the record.

**Non-Goals:**

- Claude Code's read is unchanged; its cursor and its half-the-budget rule already exist.
- The scanner is not run in parallel, and no texts of different records are batched together.
- Nothing changes in what a message is or how it is classified, so the extraction specs' existing
  scenarios hold except where a delta below states the read's place.

## Decisions

### One scanner run per batch of texts

`redact_texts` keeps its contract: one result per text, the text with each secret replaced by the
mark of its rule, and the number of places replaced. Only the loop changes: the texts are taken in
batches of `redaction.batch_texts` (32), each batch is joined with a line feed and sent once, and
every text of the batch is then replaced with the secrets the batch's report names.

Two properties make this safe. A secret is a literal string, and replacement is by literal string
per text, so a secret found anywhere in the batch is replaced wherever it stands; a text that holds
it was already reported for it when scanned alone. A rule that matches across a line feed (a private
key block is the one shape) can produce a finding that spans two texts; its literal exists in
neither text, so nothing is replaced and nothing is missed. Such a finding can still name a secret
that sits whole inside one text of the batch; that text is then replaced, which over-redacts there
at worst and loses nothing.

Measured on this host on 2026-12-16 with 500 invented texts and the installed gitleaks: one run per
text took 501 scanner runs and 10.66 s; batches of 32 took 17 runs (16 batches and the version
check) and 0.35 s for the same texts.

The deadline keeps its meaning at batch granularity: the check runs before each batch, and the
result is the texts of the batches that finished. A first read that outlasts the budget therefore
still stores a prefix, and the next turn continues, as the spec already requires. The cost of a
batch is the process start that dominated a single text: 32 texts per run instead of one is one
order of magnitude fewer processes for the same text.

### A Codex cursor that carries the pairing state

Codex classification is a pure function of what the log has stated so far: the thread and its fork
parent, each turn's declared trigger, the messages handed to the model with no completed item yet,
the completed items not yet matched, and the ids seen. The read therefore keeps that state in its
cursor beside the byte after the last whole line, the length and hash of that line, and the ids:

- a record shorter than the offset, or whose line at `offset - last_length` no longer hashes the
  same, is read from its start;
- a line without its line feed is left for the next read, as the Claude Code read already does;
- a completed item is matched against a message of the same turn in order by text, and an item that
  matched nothing stops the run, as a whole read does.

A message is classified at the end of each read, exactly as a whole read would classify it at that
end of the file. One case then differs from a whole read: a completed item that arrives after its
message was classified has nothing left to pair with. It stays in the cursor, no message is
returned for it, and the read goes on. The whole read stops instead, because a log it reads whole
can only have such an item after a message it already returned; but a cursor path that stopped
would fail every later update on the same bytes, and a failing update stores nothing, so the
ledger would stay behind for good.

### A Hermes row cursor

A read of the store for one session takes the rows with a larger id than the last one it read, in
id order: the store's `messages` table carries the index `idx_messages_session_id` on
`(session_id, id)`, recorded in the criteria for Hermes, so the query reads only the session's own
rows. What
it then needs from older rows is the copies of a message: a branch session's copy of a message
said in the session it was forked from, and the copies a retry or an edit leaves behind. So the
cursor holds one number, the last row read, and the read asks for the rows of the session and its
branch ancestors that carry the same message uids, grouping and choosing by exactly the rules a
whole read applies, and returns a message only when its returned copy is one of the new rows.

Two things follow. A row changed in place is not read again: the client changes `active`,
`compacted` and `observed`, which say which stored copy of a message stands, and the text a row
holds does not change; a group whose text differed from the one already stored would stop the
read, so nothing is guessed. And the place needs no digest of earlier rows, which is one scan of
the store per update that the cursor removes.

## Risks / Trade-offs

- **A branch forked before a message was read** can pair that message's copies with the branch as
  the root instead of the session it was forked from, where a whole read groups it with the root.
- **Two sibling branches carrying copies of one message** are grouped by the ancestor chain the
  read serves, where a whole read sees both and returns the copy of one of them; the client writes
  a branch's copies from its ancestors, so it produces neither.
- **A completed item that arrives late** costs nothing more than the message it belongs to; it
  waits in the cursor instead of stopping the read, as the whole read does, because a stopped
  cursor would fail every later update.
- **Every update still reads every session row of the store**, to know each session's source and
  branch parent; the row cursor cannot remove that, because a branch is known only from its session
  rows. A store with many sessions pays for it per update, and the cost is one pass over a table
  that grows by one row per session, not by one row per message.
- **Batching hides a cross-text finding** whose literal spans two texts; nothing is replaced for
  it and nothing was replaceable per text either, and a secret named whole inside one text of the
  batch is replaced there.
