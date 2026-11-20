## Context

The record format (notes, `record-format.md` sections 2 and 4) fixes three layers: words written by the extraction and never rewritten, readings written by agents, and a state written only by the program and rebuildable from three inputs, one of which is the question log. This change keeps the first and the third input; it does not touch readings or state.

## Decisions

- **One ledger primitive for both files.** A ledger line is the canonical JSON of `{"prev": <sha256 of the previous line>, "entry": {...}}`; the first line names an empty hash. Verifying recomputes the chain and names the first line that does not fit. A chain shows that the lines agree with each other, not who wrote them; the format says so and the session records of each agent remain the last evidence.
- **A head file pins the end.** A chain alone cannot show that its last line was edited with its link kept, or removed. Each append rewrites `<ledger>.head` (line count and last hash) atomically after the lines are on disk; verification compares the chain with it. Someone who rewrites both the ledger and its head is outside what a hash chain can show, as the format already says.
- **Appends hold an exclusive `flock` on the ledger file**, read the last line under the lock, and encode the whole batch before writing anything, write it, `fsync`, update the head, and only then close the file, which releases the lock. Several agents' hooks may append at once; without the lock two writers could name the same previous line.
- **An entry has a key; a key is stored once.** For words: agent, session, record id, time and, for a form answer, its question, the identity the extraction already refuses to return twice. For the question log: agent, session, record id, time and position in the record. Appending what is already stored adds nothing; a stored key with a different text hash stops the write before anything is written, so a rewritten word is never accepted.
- **A forked session's copy of a record is a separate entry** under its own session, because the key carries the session. Deduplicating forks is left to the view, which knows which session the person is in.
- **The marker is a convention of the record, so it lives in `conventions.toml`**: a pattern capturing an entry id and a version, `[D-14 v2]` by default, and the phrases that mark a restatement in the reply form. An agent that restates without the marker is reported with the place, as the format requires; the program never infers which entry was meant.
- **A button reply is one record.** Its key is the record alone; only a form control, whose one record answers several questions, adds the question to the key. Which controls are forms comes from the criteria files.
- **Questions in the reply text count.** Agents ask in prose too. A reply text is cut into lines, before each restatement phrase and after each question mark with the marker that follows it; each piece with a restatement phrase or a marker is a restatement, each that ends in a question mark is a question. One piece that names two different entries or versions is ambiguous and binds to none.
- **A control call refused before it ran showed nothing.** Its result is an error with a marker the criteria list (`InputValidationError` on Claude Code; 7 such refusals in 25 local logs, none for a control).
- **The question log reads only what the person was shown**: text blocks of the main thread's assistant records and the questions of the two control tools. Thinking blocks, other tool calls, sub-agent threads and records the client wrote itself (errors, synthetic replies) are not logged. A block type the criteria do not list stops the run.

## Risks / Trade-offs

- An agent may put a marker on text that does not restate the entry → the check compares the restatement's text with the reading it names; that check comes with the readings.
- `flock` is advisory and POSIX only → every writer is this program; Windows is not a target of the first phase.
