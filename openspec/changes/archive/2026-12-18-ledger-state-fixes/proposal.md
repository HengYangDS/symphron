## Why

The 2026-12-17 review found defects in the record ledgers, the agreement state, the body reader
and the CLI and hook surfaces that read them (plan W4.1–W4.15). A secret whose scanner match
crosses the newline between two batched texts is stored unredacted; the approval record is a
one-way latch that ignores a later refusal; a version is promoted to not contradicted while an
unverified answer is parked on it; English answers match only in their listed case; the body
reader keeps trailing whitespace in a reading's hash and ignores indented section headings and
fields; and several CLI and hook failures are silent or end in a traceback.

## What Changes

- Redaction of a secret whose match crosses the join between two texts of a batch, and failing
  closed on a scanner report whose shape is wrong or whose secret cannot be placed.
- Ledger append: trust the caller's `seen` read only while the head file exists; retry the
  committed read once when the first append's head appears meanwhile; let `append` compare a
  repeated key through a predicate, so `store_words` matches stored words through their marks.
- Agreement state: the latest answer to an approval question decides, with a refusal shown as
  not granted and a void or corrected version shown as not granted; a version with unverified
  answers or a typed rejection is not promoted to not contradicted; answer lists are matched
  with case folded; question-log rows are checked for a known kind and string control and call
  ids.
- Body reader: trailing whitespace is not kept in field values, section headings and grammar
  fields are read when indented up to three spaces, and the unreachable fallback is removed.
- Review and judge: a body quote that no message can claim alone still counts for a message
  contained in another accepted message; Ctrl-C during re-judging ends it without a traceback;
  no judge is stated once; `messages_ago` counts distinct messages; a stored word that lacks a
  judge field returns the failure string instead of raising; the judge stub uses UTF-8.
- Conventions: the identifier form lives once in `item_id` and the other patterns are built from
  it; relation verbs are anchored at a word boundary and accept more separators;
  `deadline_seconds` is renamed `run_timeout_seconds` and documented as one scanner run's limit.
- CLI and hook: `symphron proposals` reports a ledger fault as an error and lists one card per
  message from its latest answer, with `--limit` applied to each record; the `record status`
  hint and top-level usage name the declared forms; a configuration fault is shown on every
  session start; the Hermes update counts rows left to read and fails on unreadable rows; the
  projection states how many control questions wait for their result; the JSON reader no longer
  copies the whole input.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: secret redaction across a batch join, scan report validation, ledger head handling,
  agreement state rules (approval, promotion, case folding, question-log rows), body reading.
- `delivery`: accepted card quotes, review interruption and missing judge, restated message
  count and proposal failure channel, session-start configuration fault, Hermes unread rows,
  waiting questions in the status line, proposals listing and ledger faults.

## Impact

Source files under `src/symphron/record/`, `src/symphron/delivery/`, `src/symphron/extraction/`,
`src/symphron/reading/`, `src/symphron/cli.py`, `src/symphron/conventions.toml`, the tests and
the record and delivery specifications. No new dependency, no ledger format change, and no
migration: ledgers written before this change are read as they are.
