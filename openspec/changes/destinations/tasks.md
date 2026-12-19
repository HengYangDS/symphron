## 1. Destinations ledger and acknowledgement rule

- [ ] 1.1 Add the `[destinations]` table to `conventions.toml` and remove `[judge]`; done when a
      test reads the reason list, rule version, acknowledgement words, length limit, projection
      limit and excerpt limit from `conventions()` and the table has no `judge` key.
- [ ] 1.2 Implement `src/symphron/record/destinations.py` (mark, own typed predicate, latest
      entry in force, acknowledgement rule, pending list, counts, validation and append); done
      when its tests cover the entry shape, latest-wins, rule matching and version, and each
      refusal with the ledger unchanged.

## 2. Commands and status

- [ ] 2.1 Add `symphron destination set` and `symphron destination list` to `cli.py`; done when
      CLI tests cover a set, an item destination, a reason destination, every refusal, listing
      after the rule, the limit and the empty listing.
- [ ] 2.2 Report destined, undestined and rule-decided counts in `record status`; done when the
      report test shows the three counts over own typed words only.

## 3. Projection section

- [ ] 3.1 Add the `## No destination yet` section to `project` in `record/view.py`; done when
      tests show new undestined messages, the list cap, the backlog line, its absence with
      nothing to show, and unchanged items when the budget is tight.

## 4. Hooks

- [ ] 4.1 Mark the record before storing and apply the rule after storing in `_update`, and pass
      the record name and ledgers to `project`; done when Claude Code, Codex and Hermes hook tests
      show the rule entry and a failed rule recorded in the status.
- [ ] 4.2 Remove the judge branch of the Claude Code turn end, the review waiting line of
      `_context`, and the proposal error from the session status line; done when the hook tests
      pass.

## 5. Removal of judge and review

- [ ] 5.1 Delete `delivery/judge.py`, `delivery/review.py`, `extraction/context.py`, the judge
      configuration reader, the `proposals` command and their exports; done when the package
      imports and the usage names none of them.
- [ ] 5.2 Delete the judge, proposal and review tests and update the CLI refusal, record report
      and guide tests; done when the suite passes.

## 6. Documentation

- [ ] 6.1 Remove the judge proposals section and guide mentions from the guides and READMEs and
      document destinations; done when the guide tests pass.

## 7. Verification

- [ ] 7.1 Run the test suite, `openspec validate --all --strict`, and the format and lint checks
      on the changed files; done when all pass on the committed head.
