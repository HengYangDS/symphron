# Design

## Context

The archived positive-contracts change kept two entries under "Kept absences" that are not a
refusal or a security boundary. The first, "Projection placement", covers assertions in
`tests/test_view.py`, `tests/test_view_carry.py` and `tests/test_guide.py` that an item or its
reading is absent from the other column or section. The second, "A packaging property", is
`tests/test_packaging.py` asserting that no packaged data file matches a `.gitignore` line. The
projection text is deterministic for a given body and ledgers, so each placement can be stated
as one equality over the whole text or block; the package holds a closed list of data files, so
the packaging property can be stated as that list and the files the ignore lines leave. The
selection-equality change answered the one other non-boundary entry the same way.

## Goals / Non-Goals

**Goals:**

- No absence assertion remains in `tests/test_view.py`, `tests/test_view_carry.py` and
  `tests/test_guide.py` for placement, quote verification or the guide's versions; each is an
  equality over the whole result.
- `tests/test_packaging.py` names the complete list of the package's data files and asserts that
  the files no ignore line matches equal that list.

**Non-Goals:**

- No source change and no specification change.
- The archived change's design record is history and is not edited; this record supersedes its
  "Projection placement" and "A packaging property" entries.
- The secret and value boundaries named in the archived design stay as they are.

## Decisions

- **Whole projection text by equality.** Each placement test compares the projection's whole text
  to a literal built from the body path, its first eight sha256 hex digits, the header's count
  clause and the exact lines of the two columns. A change in wording, order or placement is then
  a deliberate edit of the test.
- **Expected text checked against its owner.** Each expected line was read from the projection
  of the scenario and checked against the specification rule it states: an unconfirmed reading
  is under "To confirm", a confirmed one under "Basis", an unverified quote is under "To
  confirm", a cut item's lines are gone, and the header counts it as cut.
- **Whole mapping for quotes.** `verify_quotes` returns one entry per quote; the two tests assert
  the whole mapping, every entry `None`, instead of asserting each key is `None`.
- **The guide's numbers, listed.** The no-version test asserts the complete list of dotted
  numbers in each guide (`["2.0", "2.0"]`, the example's words). The pattern uses digit-and-dot
  boundaries, not `\b`, so a number beside Chinese text or after a `v` is still found; a release
  version would change the list.
- **The packaging list, closed.** The test lists the five data files (`conventions.toml`, the
  three `criteria/*.toml` files and `gitleaks-rules.toml`) and asserts the files no ignore line
  matches equal that list. A new data file, or an ignore line that hides one, fails the equality.
- **One expected-text helper.** `tests/test_state.py` gains `projected(body, counts, *lines)`,
  which fills the two fixed header lines and joins the given section lines; the two projection
  test files share it.

## Risks / Trade-offs

- Exact text equality breaks on any wording change of the header or a projection line → that is
  the intent: the wording is what a person reads, and a change to it is a deliberate edit.
- The guides' dotted-number list freezes the example's two "2.0" occurrences → also intended; an
  edit of the example updates the list.
