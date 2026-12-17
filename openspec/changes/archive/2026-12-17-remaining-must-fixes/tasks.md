## 1. Records are told apart by case-folded names and ledgers paths

- [x] 1.1 Write failing tests that a configuration naming `NOTES` and `notes` is refused, that two
      records whose ledgers paths differ only in case are refused, that `record init` refuses a name
      another record holds in another case and writes nothing, and that on a disk that ignores case
      `real()` returns the directory's on-disk spelling; done when they fail on the current code.
- [x] 1.2 Compare names with `casefold()` in `records` and `declare`, key `ledgers_of` by the
      case-folded real path, and take the on-disk spelling in `real()` with `F_GETPATH` where the
      host has it; done when 1.1 and the whole suite pass.

## 2. The judge picks its message from the ledger

- [x] 2.1 Write failing tests that a message stored by another session's turn end is judged at
      its own session's Stop, that a later Stop for the same message does not run the sidecar again,
      and that the picked message is the session's latest own or control entry from the words
      ledger; done when they fail on the current code.
- [x] 2.2 Have `propose` take the session's latest own or control words entry from the ledger and
      return before the sidecar call when it has a proposal entry, and have the hook's `judge` call
      it on every Stop; done when 2.1 and the whole suite pass.

## 3. The judge's context and answer

- [x] 3.1 Write failing tests that the context of a message stored from an attachment record is
      the agent turn before it, that a passed deadline returns no context without reading, and that a
      sidecar answer whose `kind` is a list is stored as an abstention with the update done; done
      when they fail on the current code.
- [x] 3.2 Match the record by `uuid` alone in context.py, take a deadline through
      `claude_code_previous_message` into the scan, and check `isinstance(kind, str)` in
      `_answer_from`; done when 3.1 and the whole suite pass.

## 4. A form answer that is not text stops the run

- [x] 4.1 Write failing tests that a form answer of `None`, a list or an object raises
      `UnknownFormat` naming the record and stores nothing; done when they fail on the current code.
- [x] 4.2 Raise `UnknownFormat` unless every answer is a `str`, keep text answers as typed and
      leave out blank ones; done when 4.1 and the whole suite pass.

## 5. A failed rollback keeps its backup

- [x] 5.1 Write a failing test that a rollback whose restore fails leaves the run directory and
      the `before-*` files in place; done when it fails on the current code.
- [x] 5.2 Remove the run directory only after the restore reported no error; done when 5.1 and
      the whole suite pass.

## 6. A hook entry is named without a value

- [x] 6.1 Write failing tests that `GH_TOKEN=<token> $(cat ~/x)` is named `GH_TOKEN` and not the
      token, that `FOO="a b" bar` is named `bar`, that a quoted path with spaces is named by its last
      segment, and that an unparsable first token yields the placeholder; done when they fail on
      the current code.
- [x] 6.2 Tokenize with `shlex.split`, fall back to the first word's variable name or the
      placeholder, and read no program from a line that cannot be tokenized; done when 6.1 and the
      whole suite pass.

## 7. Documentation and review

- [x] 7.1 Record the change in `CHANGELOG.md` under `[Unreleased]`; done when the entry names the
      behaviour above.
- [x] 7.2 Answer the independent review of the whole change; done when every finding is answered
      in code or in `design.md`.
