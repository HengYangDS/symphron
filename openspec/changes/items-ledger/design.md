# Design

## Context

The record keeps the person's words, the questions shown to them, the versions of each reading and
the delivery log as append-only hash-chained ledgers under `records/<name>/`, beside the Markdown
body. The body is the only place items live: `parse_body` reads item headings and fields, and
`project` and `record status` parse the body each time they run; `project` also stores a new
reading version in `readings.jsonl` whenever a body's reading text differs from the latest stored
one. Destinations already name item ids read from the body. The approved product design makes the
ledger the record and the body a generated view (§6.2, §6.9).

## Goals / Non-Goals

**Goals:**

- One append-only items ledger per record, with one versioned entry per item change and the latest
  version in force.
- Reading text stays in `readings.jsonl`; the latest version for an item is its current reading.
- Item commands that validate everything before appending and regenerate the body atomically.
- A generated body in the existing record format 4 syntax, with a header that says so.
- A hand edit detected on the next command, with the changed lines named and nothing written.
- One import path, shared by `record init` and `record import`, that reads an existing body into
  the ledger and keeps the original bytes in `body.before-items.md`.
- Projection, status and destination validation read the items ledger.

**Non-Goals:**

- Applicability (`where`) fields on items and projection selection by paths; that change follows
  later, and an item record gains its `where` field then.
- Binding a restatement to a version by its text; the marked form stays until then.
- Rewriting any existing words, questions, readings or destinations ledger.
- A command that edits an item field other than through the commands below, or a command that
  deletes a ledger entry.

## Decisions

**Items ledger entry.** Each line is the usual `{"prev", "entry"}` chain entry; the entry is:

```json
{
  "kind": "item",
  "id": "G-1",
  "version": 1,
  "level": "goal",
  "state": "active",
  "fields": {"Words": "「keep my words」", "Carrier": "the guide", "Plan": "notes/plan.md"},
  "action": "create",
  "at": "2026-12-19T08:00:00Z",
  "by": {"agent": "claude-code", "session": "<session>"}
}
```

`fields` holds every body field except `Reading`, keyed by the label the body grammar writes
(`Words`, `Relations`, `Carrier`, `Plan`, `Held by`, `Answered by`, …), with values trimmed of
trailing whitespace. `action` is one of `create`, `change`, `state`, `withdraw`, `split`. `by` is
exactly one of `{"agent": "<client>", "session": "<id>"}`, `{"person": true}` and
`{"rule": "import", "version": 1}`. Each entry is a full snapshot of the item at that version.
The latest version of an id in ledger order is in force; versions of one id start at 1 and
increase by one, and the append key `("item", id, version)` refuses a version written twice.
Entries of another kind are skipped on read; a known-kind entry with a missing or mistyped field
stops the read with an error.

**Readings.** `readings.jsonl` owns reading text. The item record never holds it. The latest
reading version whose `entry` is the item id is the item's current reading; an item with no
version has none. `item add --reading` and `item read --text` append a version with the next
number for that id and the same UTC time as the command, through `reading_entry` and the reading
key. A text equal to the latest version's text is refused as unchanged. Import stores a version
for each imported item that has a reading text and whose text differs from the latest stored
version.

**Commands.** `symphron item` has six subcommands, all taking `--record NAME` and the optional
pair `--agent AGENT --session ID` (both or neither; neither records `{"person": true}`):

```text
item add --record NAME --id ID --level LEVEL [--state STATE] [--reading TEXT]
         [--field LABEL=VALUE]...
item change --record NAME --id ID [--level LEVEL] [--field LABEL=VALUE]...
item read --record NAME --id ID --text TEXT
item state --record NAME --id ID --state STATE
item withdraw --record NAME --id ID
item split --record NAME --id ID --into ID [--into ID]...
```

The record must be declared and in force. `add` requires an id that matches the marker's id
pattern, has never been written, a level in the conventions' list, a state in the list (default
`active`), non-empty field values with no repeated label and no `Reading` label, and a reading that
is non-empty when given. `change` requires an existing item that is not withdrawn or replaced, a
level in the list when given, field values with no repeated label and neither `Reading` nor
`State`, and at least one value different from the current version. `read` requires an existing
item that is not withdrawn or replaced and a non-empty text different from the latest version.
`state` requires an existing item, a state in the list other than `withdrawn`, and a state
different from the current one. `withdraw` requires an existing item not already withdrawn and
writes `state: "withdrawn"`. `split` requires an existing item not withdrawn or replaced and at
least two ids that match the marker's pattern and have never been written; it appends version 1 of
each new item, copied from the old item's level, state and fields except `Reading`, with action
`split`, and the old item's next version with `state: "replaced"` and action `split`, all in one
append. Every item state that is projected is checked with `body_defects` for its candidate
before appending, which is where the required-field check moves from the status read. A refusal
names the offending id, label, value or defect and writes nothing.

**Generated body.** `render(items, readings)` produces the body text from the item versions and
the latest readings: the generated header comment, then each item in order of first appearance in
the ledger, separated by a blank line, as `### <id> · <level> · <state>` followed by its fields as
`- <Label>: <value>` lines. The fields are written in the order `Words`, `Reading`, `Relations`,
then the remaining labels in the order the version stores them; a field absent from the version
is not written. The header is one HTML comment line that says the file is generated from the
items ledger and names the commands. The text is valid input to `parse_body` and reads back to
the same items. After every write command the body is replaced with it in one atomic step
(`reading.replace_file`) and `declared.json`'s body hash is updated to its hash.

**Hand-edit detection.** Before any item command appends, it compares the body file with the text
the ledger generates and stops when they differ, reporting the first differing lines (`line N:
expected ..., found ...`) and writing neither a ledger entry nor the body. A missing body is
reported as changed from line 1. `record status` reports the same difference as a fault line
beside the hashes. `record import` checks this only when an items ledger already exists, which it
refuses anyway.

**Import path.** `adopt(ledgers, body_path, now)` is one function used by `record init` and
`record import`: it parses the body with `parse_body`, refuses an existing `items.jsonl` or
`body.before-items.md`, writes the original body bytes to `body.before-items.md` with read-only
permissions, appends version 1 of each item with action `create`, `by` the import rule, stores
reading versions, writes the generated body and updates `declared.json`. `record init --body PATH`
over an existing file runs this after its configuration checks pass; with `--new` and a PATH that
does not exist it creates the ledger folder, an empty `items.jsonl` (no lines), the generated empty
body and `declared.json`, refusing `--new` when PATH exists and refusing a missing PATH without
`--new`. `record import --record NAME` runs `adopt` on a declared, in-force record whose body
exists. A record whose items ledger is missing but which has ledgers from before this change (or
none) reports in `record status` that it needs `record import`.

**Projection and status.** `project` loads items from the items ledger beside the readings ledger
and the latest reading text for each id from `readings.jsonl`; it no longer parses the body or
stores reading versions. The projection header's digest is the hash of the generated body text.
`record status` counts items and computes defects from the items ledger, and reports a missing
items ledger as a fault naming `record import`. `destination set` checks the item id against the
items ledger. An existing body parse requirement stays: the parser and its tests remain for the
body grammar, and `parse_body` is what import reads.

## Alternatives considered

- **Keep the body as the source and record history in the ledger beside it.** Rejected: two
  owners of the same item would have to be reconciled on every read, and a hand edit would still
  be silently adopted.
- **Store reading text in the item version.** Rejected: `readings.jsonl` already versions reading
  text and the agreement state is computed per version; keeping it in one ledger avoids two
  copies that can disagree.
- **Import lazily in the projection hook.** Rejected: the hook runs on every prompt and must stay
  bounded; a one-time import through `record init` or `record import` is explicit and accepted
  once per record.

## Risks / Trade-offs

- A record not yet imported stops projecting until the person or agent runs `record import`. The
  hook's failure context names the fault, and `record status` names the command.
- A person who edits the generated body by hand gets a refusal naming the changed lines rather
  than a silent revert; the edit is not applied and the body stays as they wrote it until they
  restore it or make the change with a command.
- Imported items lose free text in the body outside items (section headings, prose). The original
  bytes stay in `body.before-items.md`.

## Migration

Existing `words.jsonl`, `questions.jsonl`, `readings.jsonl` and `destinations.jsonl` are not
rewritten. Each declared record is imported once with `symphron record import --record NAME`;
`record init` imports a body it is given. The original body is kept read-only in
`body.before-items.md` beside the ledgers until the migration is accepted.
