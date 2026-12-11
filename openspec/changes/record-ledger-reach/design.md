## Context

The proposal states the three gaps. The record-in-force design settled the record grammar, the
agreement computation and the projection's rules; this Change keeps them and changes how the ledgers
are fed and which sessions a record names.

## Goals / Non-Goals

**Goals**

- An update's work grows with what is new in the session records, not with their size.
- The words of every session a record serves reach its ledgers without the person running a command.
- A record narrowed to a conversation keeps serving it across the session ids the client gives it.
- The update's limit and the hook's timeout are one fact.

**Non-Goals**

- The record grammar, the agreement state, the projection and its budget rules.
- Codex and Hermes readers; where a cursor joins them is stated below.
- Following a forked session, or a continuation the client states nowhere.

## Decisions

1. **A cursor per session record, beside the ledgers.** The update keeps, for each record file it
   has read, the byte offset after the last whole line, the hash and length of that line, and the
   reader's open state. A pass reads complete lines from the offset; a line without its line feed is
   not yet written and waits. Before reading, the stored last line is read again and hashed; a file
   shorter than the offset or whose line differs was rewritten or replaced, and is read from its
   start with a fresh state. Re-reading is safe because storing words and questions adds nothing
   twice. The alternative, a faster full read, still grows with the record and fails the same way at
   twice the size.
2. **One pass yields the words and the question log.** The words reader, the question reader and the
   refusal scan each read the whole record today. One reader now walks each line once and feeds both.
   What crosses a line boundary becomes explicit state carried in the cursor: the buttons offered and
   still open, the form calls asked, and the questions of an assistant record whose control calls have
   no result yet. Such a record's questions are numbered and stored once every one of its calls has a
   result, skipping a call refused before it was shown, so the positions are the ones a full read
   gives. The checks that refuse a record seen twice hold within a pass; across passes the ledgers'
   keys do that work, and a repeat that differs stops the store as before. The readers become
   walkers that take one record at a time, and a whole read is the walker fed every record, so the
   two paths cannot drift. A survey of the installed Skills, the Skills library and market, the
   agent-native CLI catalogue and the installed tools found no incremental reader for a
   client's private record format; the product stays on the standard library.
3. **A pass stops at a share of the limit, and the place moves only with what is stored.** Reading
   stops at a record boundary when half the update's limit is spent; the rest stores the words and
   questions read. The cursor is written only when everything read in the pass is stored. A store
   stopped at its deadline leaves the cursor where it was, and the next pass reads the same lines
   again and scans only what is not yet stored, so each pass makes progress. The status says how many
   bytes of the sessions' records remain, and the projection's status line repeats it.
4. **The update reaches every session the record serves.** After the session that ended the turn,
   the update continues the record's other cursors whose files have grown, then the sessions the
   record names that it has not read yet, found beside the current record under the name the
   client's criteria give. A file that is not there is named in the status, not guessed elsewhere.
   The alternative, a command the person runs over old records, keeps calling on the person and
   misses each later continuation.
5. **A session is named by its session id or its conversation id.** The client's criteria may name an
   environment variable that holds the conversation id. Claude Code's desktop app sets
   `CLAUDE_CODE_HOST_SESSION_ID` for the conversation; it was the same across the session ids two
   conversations took on this host, and it is inherited by the processes the client starts, hooks
   among them. A record lists conversation ids in its own `conversations`, beside `sessions`: a
   conversation id names no session record, so listing it among the sessions would make the update
   look for a file that never exists and report it missing on every turn. `conversations` decides
   which sessions are served; `sessions` also names the records the update reads. One conversation
   listed by two records in force is a fault, as one session is. A name the person gives a
   conversation was considered and refused: titles change (one
   conversation's title changed between its two session ids) and repeat (scheduled runs share one).
   A compaction record's link to the earlier session was refused too: on this host it pointed into
   the earlier record in one continuation and into no record at all in the other.
6. **One timeout.** The conventions declare the hook timeout and the allowance kept inside it for
   starting and answering; the update's limit is their difference. The installer writes the timeout
   from the conventions. The plugin's `hooks.json` is a static file its client reads, so it carries
   the same number and a test holds it to the conventions; generating it would add a build step for
   one file. The Codex plugin's `hooks.json` is the earlier delivery check, which reads no session
   record; it keeps its own timeout, and the entries the installer writes for Codex carry the
   declared one.
7. **`record init` declares what the record needs.** `--session` and `--conversation` (each
   repeatable) narrow the record, and a record needs a scope, a session or a conversation, as the
   configuration accepts. A session or conversation that a record in force already serves is refused
   before anything is written. `--budget` sets the projection's budget. Hand-writing the configuration stays possible; the product no longer
   requires it.

## Risks / Trade-offs

- **The conversation variable is not documented by the client.** It is read from the criteria like
  every other field the product relies on, with the client versions it was checked on, and a session
  without it is served by its session id alone.
- **The first update after the Change reads each record from its start**, a few turns of work for
  large records; the projection says how much remains, so an unverified quote is not mistaken for
  absent words.
- **A record copied inside another session's record** is read twice, once from each file. The keys
  are equal and the entries are equal when the copy is whole; a copy whose context differs at its
  start stops the store and is reported, as any differing repeat is.
- **Old records are re-read when they grow.** A record the client no longer writes does not grow,
  and its cursor costs one stat per update.

## Migration

- A configuration and ledgers written before this Change keep their meaning; no file is rewritten.
- The installer's next `--apply` writes the declared timeout into each agent's entries; an entry
  with another timeout is replaced, not added beside.
- The machine this was measured on is migrated after the Change lands, as the record-in-force design
  states: declare the two records with their conversation and session ids, let the update read their
  sessions, compare the two projections, then retire the older projector.
