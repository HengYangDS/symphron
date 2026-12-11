## 1. The update reads what is new

- [x] 1.1 Read a Claude Code session record in one pass that yields the words and the question log
      together, carrying the open offer, the asked form calls and the questions awaiting a call's
      result as state; done when one pass over invented records gives the same words and questions,
      with the same positions, as the two full reads it replaces.
- [x] 1.2 Keep a cursor per session record beside the ledgers, read only complete lines from it, and
      read a record again from its start when it is shorter than the cursor or its last read line
      differs; done when a second update reads only the lines appended since the first, and a
      rewritten record is read again with nothing stored twice.
- [x] 1.3 Stop reading at half the update's limit, store what was read, and move the cursor only when
      all of it is stored; report the bytes left in the status and in the projection's status line;
      done when an update stopped part way leaves its cursor unmoved and the next update stores the
      rest.
- [x] 1.4 Withdraw buttons whose call was refused before it ran, recognise an MCP server's refusal
      of a call's arguments, and let a deadline that cuts a secret scan short end the store with
      what was scanned; done when a refused call's labels answer nothing, one whose options are not
      objects and was refused is read while one that was shown stops the read, and a scan cut by the
      deadline returns the texts scanned before it.
- [x] 1.5 Answer the independent review: store questions without scanning those already stored,
      read each session record on its own so one that cannot be read names itself and stops no
      other, find a named session where it was read before, continue only the sessions a record
      names, fail when the session's own record is not there, log a call that never had a result
      at the next prompt, keep an unlabeled option out of the cursor, and test a read and a store
      stopped by the limit; done when each has a test and the suite passes.

## 2. The update reaches every session the record serves

- [x] 2.1 After the session that ended the turn, continue the record's other sessions: those it has
      read before whose records grew, then those it names that it has not read, found beside the
      current record under the name the criteria give; done when one end of turn stores the words of
      two sessions of one record, and a named session whose record is absent is named in the status.

## 3. A session is named by its conversation

- [x] 3.1 Name the conversation variable in the Claude Code criteria, add `conversations` to a
      record's declaration, and serve a session whose conversation id a record lists, as well as one
      whose session id it lists; done when a record listing only a conversation id serves a session
      that carries it, and a session without the variable is served by its session id alone.

## 4. One timeout

- [x] 4.1 Declare the hook timeout and the allowance inside it in the conventions, derive the
      update's limit from them, and have the installer write that timeout; done when the installed
      entries carry the declared timeout and the update's limit is the timeout less the allowance.
- [x] 4.2 Set the plugin's hook timeouts to the declared value and hold them to it in a test; done
      when the test fails on a plugin timeout that differs.

## 5. `record init` declares what a record needs

- [x] 5.1 Accept `--session` and `--conversation` (each repeatable) and `--budget` in `record init`,
      and require a scope, a session or a conversation; done when a record with sessions and no scope
      is declared, one with none is refused, one naming a session another record serves is refused,
      and the declared budget is written.

## 6. The words and the checks

- [x] 6.1 Record the change under `Unreleased` in `CHANGELOG.md` and update the guide's `record init`
      usage in English and Chinese; done when both name `--session`, `--conversation` and
      `--budget`.
- [x] 6.2 The suite, static analysis, `openspec validate --all --strict` and the lane's format check
      pass on the commit; done when each reports pass.
