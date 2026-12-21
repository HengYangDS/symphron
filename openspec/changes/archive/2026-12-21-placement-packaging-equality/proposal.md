## Why

The owner's shared rules require tests to state the valid contract positively: the complete
accepted set by equality. An absence is allowed only for a refusal or a security boundary. The
archived positive-contracts change kept two entries under "Kept absences" whose absences are
neither: "Projection placement", where `tests/test_view.py`, `tests/test_view_carry.py` and
`tests/test_guide.py` assert an item is absent from the other column or section, and "A packaging
property", where `tests/test_packaging.py` asserts no packaged data file matches a `.gitignore`
line. The earlier selection-equality change replaced the one other non-boundary entry the same
way; these two remained.

## What Changes

- Each placement assertion in the three projection tests becomes one equality over the whole
  projection text, or over the whole projection block of the worked case. The `verify_quotes`
  results in `tests/test_view.py` become one equality over the whole mapping, and the guide's
  no-version test asserts the complete list of dotted numbers in each guide.
- The packaging test names the complete list of the package's data files and asserts that the
  files no ignore line matches equal that list.
- The archived positive-contracts design record is not rewritten; this change's design record
  supersedes its "Projection placement" and "A packaging property" entries.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: the tests state accepted behavior; no specification changes.

## Impact

Files under `tests/` only: `tests/test_state.py` (one expected-text helper), `tests/test_view.py`,
`tests/test_view_carry.py`, `tests/test_guide.py`, `tests/test_packaging.py`. No source,
specification, documentation or package metadata changes.
