# Design

## Context

The archived positive-contracts change kept six absence assertions under "Review and listing
selection": a reviewed card not shown again, a card cleared by a quote left out of
`--accepted`, a card without a reading not shown, a card of another record not shown, and a
limit applied per record. A peer review of the ETHOS positive-contract scan of `204322b` read
the rule differently: an absence is allowed only for a refusal or a security boundary, and
selection is an ordinary specified output whose value is deterministic. The output of each of
the six scenarios was read from the command, and one equality over the whole output states it.

## Goals / Non-Goals

**Goals:**

- Each of the six selection sites asserts the command's whole output by equality; no negative
  assertion remains there.

**Non-Goals:**

- No source change and no specification change.
- The other recorded absences stay: the secret and value boundaries (`test_record_secrets`,
  `test_judge_redaction`, `test_install_check`), projection placement, the packaging property,
  and the randomized hidden-message property in `test_every_record_is_accounted_for`, which is
  a boundary over every input transcript.
- The archived change's design record is history and is not edited; this record supersedes its
  "Review and listing selection" entry.

## Decisions

- **Whole output, exactly.** Each test compares the full printed text (the review prompt with
  one card and its trailing count, the `--accepted` listing, the `--limit 1` listing) to the
  literal string the command prints. A wording or selection change is then a deliberate edit of
  the test.
- **Expected text checked against its owner.** Each expected string was read from the printed
  output for that scenario and checked against the specification rule it states: a reviewed
  message is not shown again, a quote clears a card whose message it is in, and `--limit`
  applies to each record.

## Risks / Trade-offs

- Exact output equality breaks on any wording change of the prompt or listing → that is the
  intent: the wording is what the person reads, and a change to it is a deliberate edit of the
  test.
