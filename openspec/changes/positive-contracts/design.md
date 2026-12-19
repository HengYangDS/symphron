# Design

## Context

The classification sorted every `assertNotIn`, `assertFalse(... in ...)`,
`assertFalse(... .exists())`, `assertIsNone` and `assertNotEqual` under `tests/` into
three classes: reverse patch (an old name or a former wrong output is absent), boundary
(the effect of a refusal or a secret not stored), and legitimate absence (the specified
result is an absence, already asserted exactly).

## Goals / Non-Goals

**Goals:**

- No reverse patch remains: each is a positive equality or a closed set.
- No assertion that can never fail remains.
- A boundary check asserts the declared result: the exit status, the exact stored text, or
  the state left unchanged.

**Non-Goals:**

- No source change: an expected value is the accepted behavior, taken from the source's
  declared messages and the specification, not a new behavior.
- Legitimate absences stay: an empty list, `None` from a function documented to return
  `None`, a ledger that is not created, each a positive statement of the specified result.

## Decisions

- **The expected value is read from its owner.** A message comes from the source line that
  prints it, a field set from the code that writes the entry, a state from the state
  specification; a value is checked against that owner before it is written into a test, so
  a test never freezes a defect.
- **An unchanged file is an equality.** Where a refusal must leave a file as it was, the test
  compares the bytes or digest before and after, not one key's absence.
- **A retired name leaves the tests.** Where a test asserted that a retired flag, field or key
  is gone, the exact set that remains is asserted and the old name stays only in history.

## Risks / Trade-offs

- An exact expected text breaks on any wording change → that is the intent: the wording is
  the contract a person reads, and a change to it is a deliberate edit of the test.

## Kept absences

Each absence left under `tests/` is the specified result, with the positive result asserted
beside it:

- **Secret and value boundaries.** `test_record_secrets`, `test_judge_redaction` and
  `test_install_check` check that a raw secret, or a value from another tool's command, reaches
  no byte the product writes, sends or prints, in any field. A secret may appear in any field,
  so an absence over the whole carrier is the boundary itself; each site carries a `boundary:`
  comment, and the exact redacted text or named entry is asserted next to it.
- **Projection placement.** `test_view`, `test_view_carry` and `test_guide` check which column
  or section an item belongs to. The specification places an item in one place, so its absence
  from the other is half of that contract; its presence where it belongs is asserted exactly.
- **Review and listing selection.** `test_review`, `test_review_measures`,
  `test_proposal_listing` and `test_every_record_is_accounted_for` check that a reviewed message
  is not shown again, that a limit applies, and that a hidden message is not taken. The messages
  that must appear are asserted beside each.
- **A packaging property.** `test_packaging` checks that no packaged file matches an ignore
  pattern, a property over every file in the package.

## Answers to the independent review

- **The Codex place, whole.** The specification says a place holds identities, counts and
  fingerprints, never a message's text, in any field. The three place tests now assert the
  whole place by equality, the log's tail read from the log itself.
- **The check prints no value.** The whole-report absence in `test_install_check` is restored
  as a stated boundary, since it is the one end-to-end check of that requirement.
- **The README section.** Its text is asserted by equality, so install steps cannot be added
  to it unnoticed.
- **The usage.** The two usage tests become one equality over the whole usage output.
- **Refusals and selections.** The two `assertNotEqual(code, 0)` left in
  `test_ledger_sessions` assert 1; the stored words, the done item's projection, the
  environment names, `to_verify` and the projection's status lines are stated exactly.
- **Redaction.** The texts split across a join and the judged question are stated exactly; the
  refusal that must not carry the reported value states its whole message.
- **A pattern computed from its source.** The convention patterns are written as literals.
- **Closed key sets.** The `project` key set in `test_packaging` fixed metadata unrelated to the
  version, so it is replaced by the version rule itself. The install report, agent and declared
  record key sets stay closed: each is the whole structure the specification gives that output,
  so a new field there is a contract change and a deliberate edit of the test.
