## 1. Fix Codex cross-read pairing and the copied-record guard

- [x] 1.1 The Codex place keeps each completed item's id, time and text fingerprint, never its
      text, and pairing searches the turn's waiting items by fingerprint; done when a test pairs an
      item carried from an earlier read with its message and another pairs a message past a stale
      item.
- [x] 1.2 A message returned without its item carries its fingerprint, and a later item with the
      same fingerprint is dropped while a different text stops the read; done when both tests pass
      and the place holds no text.
- [x] 1.3 A copied record after a message returned in an earlier read stops the read; done when
      the continued read raises naming that message.

## 2. Fix Hermes continued reads

- [x] 2.1 A new copy of a message already returned in the session is counted, not returned again;
      done when a continued read returns no message and counts the new copy.
- [x] 2.2 The row query streams rows and stops at a message boundary once the deadline passes, with
      the left-over count from a count query; done when a read past its deadline stops before
      fetching every row and reports the same remaining count.
- [x] 2.3 The copies query binds uids in bounded chunks, SQLite errors become `UnknownFormat`, and
      sessions, rows and copies share one transaction; done when a store with more uids than one
      chunk reads correctly and a file that is not a database stops with `UnknownFormat`.

## 3. Fix Claude Code form state and question splitting

- [x] 3.1 An answered or refused form call leaves the carried state, and a form call without an id
      stops the run; done when the state after an answer has no entry and a later record naming the
      call is left out.
- [x] 3.2 A run of question marks is one piece; done when `"Ship it??"` and `"Ship it?? [D-1 v2]"`
      each yield one question with the marker bound to it.

## 4. Fix the Chinese sentence split

- [x] 4.1 A reading is cut at a `。` without a following space; done when a two-sentence Chinese
      reading shows only its first sentence and the cut mark.

## 5. Fix criteria truth

- [x] 5.1 `redacted_thinking` is an unshown block; the origin heading sits above `[origin]`;
      `peer` leaves the generated turn origins; the output prefix tags are listed; done when the
      tests for an unshown redacted block, a pending peer turn origin and the new prefixes pass.
- [x] 5.2 The Codex walk counts an `unchecked_version` for a session header outside
      `checked_versions`; done when a checked and an unchecked header give 0 and 1.
- [x] 5.3 The question-control fields are named by role in the criteria and read by those names;
      done when the question-control tests pass with the role names.

## 6. Verify the change

- [x] 6.1 The full test suite, static check, format check and `openspec validate --all --strict`
      pass; done when each reports success.
