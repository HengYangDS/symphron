## 1. One whole-file writer

- [x] 1.1 Write failing tests that the one writer keeps a symbolic link and writes its target,
  keeps an existing file's permission bits, creates a new file readable only by its owner, leaves
  the old content and no scratch file when the replace fails, and that `record init` over a
  linked `config.toml` keeps the link; done when they fail on the current code.
- [x] 1.2 Move `install.fileio.atomic_bytes` to `reading` as the one writer, and make
  `install.fileio`, `record.config.extend`, `registry.declare`, `record._write_head` and the
  hook's state-file writes call it; remove `record.config.replace_text`; done when 1.1 and the
  whole suite pass.

## 2. One bounded JSON reader

- [x] 2.1 Write a failing test that no module under `src/symphron` outside `reading` calls
  `json.loads` or `json.load`, and one that `record status` reports a record whose session status
  is nested too deep and exits 0; done when they fail on the current code.
- [x] 2.2 Replace the six direct parses in `registry`, `extraction.context` and `judge` with
  `reading.loads`; done when 2.1 and the whole suite pass.

## 3. The judge's ledger snapshot

- [x] 3.1 Write a failing test that `last_restated` uses an empty ledger snapshot as it is and
  does not read the ledger again, and keep the read-count test of a judged turn end; done when
  the new test fails on the current code.
- [x] 3.2 Replace `keep` on `append`, `store_words` and `store_questions` with an opt-in
  `with_entries` return, carry the stored entries in a `Ledgers` value from
  `hook._claude_code_work` to `judge.last_restated`, and read a ledger there only when the update
  did not store to it; done when 3.1 and the whole suite pass.

## 4. One status write per update

- [x] 4.1 Write a failing test that a judged turn end whose proposal cannot be stored writes the
  session status exactly twice and the second write holds both the update's outcome and the
  failure; done when it fails on the current code.
- [x] 4.2 Run the judge from `_update`'s `after` step and merge its failure into the outcome
  status; remove `_note_proposal_failure` and adjust its tests; done when 4.1 and the whole suite
  pass.

## 5. The hook module split by job

- [x] 5.1 Move the per-session state functions from `delivery/hook.py` to
  `delivery/session_state.py`, and the local-time tests from `tests/test_hook.py` to
  `tests/test_hook_status.py`; done when the suite passes and both files measure under 450
  effective lines.
- [x] 5.2 Fix the stray line in `record.append`'s docstring; done when the docstring reads as one
  paragraph.

## 6. Documentation and review

- [x] 6.1 Record the change in `CHANGELOG.md` under `[Unreleased]`; done when the entries name the
  behavior above.
- [ ] 6.2 Answer the independent review of the whole change; done when every finding is answered
  in code or in `design.md`.
