## Why

The owner's shared rules require tests to state the valid contract positively: the complete
accepted set by equality. An absence is allowed only for a refusal or a security boundary. The
archived positive-contracts change kept an entry, "Review and listing selection", that named
four test files: six absence assertions in `tests/test_review_measures.py` (lines 122 and 184),
`tests/test_review.py` (lines 166, 362 and 405) and `tests/test_proposal_listing.py` (line
140), and the hidden-message property in `tests/test_every_record_is_accounted_for.py`. An
ETHOS positive-contract scan of the landed head flagged the one at
`test_review_measures.py:184`. Review and listing selection is neither a refusal nor a security
boundary: the printed output of each scenario is deterministic, so the positive form is one
equality over the whole output. The hidden-message property refuses sidechain records and is an
origin boundary; it stays, with its reason stated in the design.

## What Changes

- Each of the six selection absences is replaced by an equality over the whole text the command
  prints for that scenario: the `--accepted` listing, the review prompt with its trailing count,
  and the `--limit 1` listing.
- The archived positive-contracts design record is not rewritten; this change's design record
  withdraws its "Review and listing selection" entry for the three selection files and restates
  the hidden-message property as an origin boundary with the reason.
- `tests/test_every_record_is_accounted_for.py` carries a `boundary:` comment naming why its
  hidden-message assertion is a boundary.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: the tests state accepted behavior; no specification changes.

## Impact

Files under `tests/` only. No source, specification, documentation or package metadata changes.
