## Context

Three rounds of audit have run on 0.10.4. This Change fixes the third round: 13 Must-fix, 24
Should-fix and the small Nice-to-have findings from five read-only audits (record core; view and
delivery; extraction; install; command line, screen and reading). Each fix starts with a test
that fails first.

## Goals / Non-Goals

**Goals:** every Must-fix and Should-fix finding is fixed with a regression test; the small
Nice-to-have findings that are one-place corrections are fixed too.

**Non-Goals:** no new command, no new record format, no change to behaviour for ordinary inputs.

## Decisions

- **Refactors done with the fixes:** the duplicated Hermes list parsing in `hermes_hooks.py` and
  the duplicated Claude Code and Codex hook flow in `delivery/hook.py` are merged; the existing
  tests cover both.
- **Two findings kept as they are, with reasons:** redaction keeping the first rule for a repeated
  secret follows the specification's secret-level wording, so it is left unchanged. The waiting
  section's room differs between the projection path and the waiting-only path; the accepted
  tests (`test_trouble_and_waiting_messages_alone_never_bring_the_projection` and
  `test_messages_left_out_of_a_projection_are_listed_at_the_next_prompt`) pin both behaviours,
  and the audit finding is a design trade-off rather than a defect, so the code is left as it
  is.
- **Destination mark:** created atomically by staging and linking; an unreadable existing mark
  raises a fault naming the file instead of counting every row as older.
- **Install apply against a concurrent edit:** the update is computed from the bytes the run
  backs up, so a change written after the plan is either preserved or reported, never lost.
- **Usage text:** built from one constant for the top-level and `record init` usages.

## Risks / Trade-offs

- Tightening install's declared-entry check to exact keys can report a user's edited entry stale
  that was previously present; the plan and check say why, and apply rewrites the declared one.
- `record render` and `record import` on an expired record now name `record extend` in the fix;
  the refusal and exit code are unchanged.

## Independent review findings and answers

The independent review of `d17ebad` raised five findings; all are answered:

1. **An absent reply-form block reported the literal `absent` as its block hash.** Fixed:
   `_compared` in `install/check.py` reports the sha256 of the empty block beside the source
   hash. Test: `test_an_absent_block_reports_both_hashes`.
2. **The lenient Hermes scan refused a flow-style item in another program's event.** Fixed:
   `_item_fields` and `_span_command` take `strict`; `other_commands` skips a flow-style item
   instead of refusing the file. Test: `test_another_events_flow_item_does_not_refuse_the_file`.
3. **A no-item import failing after the body was replaced deleted its only backup.** Fixed:
   `_discard_before_commit` puts the original body back before removing the backup and the
   empty ledger, and keeps the backup if the body cannot be written. Test:
   `test_a_failure_after_the_body_was_replaced_puts_the_body_back`.
4. **The destination mark leaked a scratch file when another writer won the race, and failed on
   filesystems without hard links.** Fixed: the scratch file is removed in `finally`; an
   unsupported-link error falls back to one exclusive create. Tests:
   `test_a_mark_another_writer_made_first_leaves_no_scratch_file` and
   `test_a_filesystem_without_links_still_gets_the_mark_whole`.
5. **Four fixed behaviours had no test.** Added tests for the same-timestamp restatement
   identity, the `behind_rows` status text, a rewritten form with changed answers and a user
   record with an empty content list.
