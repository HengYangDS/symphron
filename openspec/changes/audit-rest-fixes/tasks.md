## 1. Guides and specs state where confirmation works

- [x] 1.1 Make `docs/en/guide.md` and `docs/zh/guide.md` state that a reading can be confirmed only
      in Claude Code and that Codex and Hermes store the answer without binding a reading; done
      when both guides say so where they describe confirmation, and the lines no longer claim it
      for the other two agents.
- [x] 1.2 State in the Hermes ledger-update requirement that the hook extracts and stores the
      session's words and that a control reply keeps its question with the message; done when the
      delivery spec delta reads that way.

## 2. The sidecar's deadline stops everything it started

- [x] 2.1 Write a failing test that a sidecar which starts a child and sleeps past its deadline
      leaves no child process running and records an abstention naming the deadline; done when it
      fails on the current code.
- [x] 2.2 Run the sidecar in a new session in `judge._run`, kill its process group on timeout and
      reap it; done when 2.1 and the judge suite pass.

## 3. No delivery log for a failed projection

- [x] 3.1 Write failing tests that a prompt whose projection fails writes no line to
      `deliveries.jsonl` for each agent, and that a successful delivery still logs one line without
      an `ok` key; done when they fail on the current code.
- [x] 3.2 Write the delivery log entry only when `_context` made a projection; done when 3.1 and
      the hook suites pass.

## 4. `record init` validates before it writes

- [x] 4.1 Write a failing test that `record init` whose resulting configuration is refused (a name
      whose ledgers folder another record already names) leaves `config.toml` and the existing
      `declared.json` as they were; done when it fails on the current code.
- [x] 4.2 Check the complete new configuration with `records(home, today, text=joined)` before any
      write, return the record from that result, and delete `overlap()` and the duplicated checks;
      done when 4.1 and the record suites pass.

## 5. Stores refuse entries the state computation refuses

- [x] 5.1 Write failing tests that a message, or a question, with a time without a zone raises
      `StateFault` from the store and writes no line; done when they fail on the current code.
- [x] 5.2 Share `state._checked` as `checked_rows`, call it from `store_words` and `store_questions`
      before appending; done when 5.1 and the whole suite pass.

## 6. Installer faults

- [x] 6.1 Write failing tests that `{"hooks": {"Stop": null}}` makes plan, check and apply report
      the file as refused without raising `TypeError`, that an apply raising a non-OS error
      restores what the run wrote, and that an uninstall whose item raises reports it and still
      processes the other items; done when they fail on the current code.
- [x] 6.2 Type-check the event value in `_states`/`_held_as_declared` through `_commands`, roll
      back on any exception in `apply`, and report per-item errors in `uninstall`; done when 6.1
      and the install suites pass.

## 7. The projection fit is linear

- [x] 7.1 Write a failing test that projects a body of three thousand items and asserts the time
      is well under the hook's timeout; done when it fails on the current code.
- [x] 7.2 Keep a running total of kept item weights in `project`; done when 7.1 and the view tests
      pass.

## 8. The old Claude Code plugin is removed

- [x] 8.1 Remove `adapters/claude-code` and the tests that read it; done when no test or document
      names the plugin and the whole suite passes.

## 9. Ignored flags are refused

- [x] 9.1 Write failing tests that `record extend --body x` and `proposals review --stats` exit 2
      with the usage and change nothing; done when they fail on the current code.
- [x] 9.2 Refuse `--body` in `record extend` and `--stats`/`--accepted` with `review`; done when
      9.1 and the CLI tests pass.

## 10. Dead code

- [x] 10.1 Reduce `install/__init__.py` to the names its consumers import, unify the chain walk of
      `verify` and `committed_entries`, read `TIMEOUT` from `extraction.conventions()`, and make the
      context function public without the forwarder; done when the whole suite passes and no caller
      is left unbound.

## 11. Documentation and review

- [x] 11.1 Record the change in `CHANGELOG.md` under `[Unreleased]`; done when the entry names the
      behaviour above.
- [x] 11.2 Answer the independent review of the whole change; done when every finding is answered
      in code or in `design.md`.
