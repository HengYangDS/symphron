## Why

Two read-only reviews of `src/symphron` on 2026-12-25 found one defect and six places where one
fact lives in several modules.

- The ponytail audit: a Codex message can enter the words ledger under two identities. A read that
  stops between the message record and its completed item stores it under the message record's id;
  a whole read of the same log stores it under the completed item's id, and a difference in
  evidence alone makes the store refuse it. The ledger is append-only, so the duplicate stays.
- The architecture review: the on-disk layout of a record's ledgers, the serving and update rules
  of the three agents, the inspection behind install's plan, check and apply, the owner of stored
  questions and the extraction primitives, the building of items from the items ledger, and the
  test "a record is in force today" are each spelled in several places, so a change to one rule
  has to reach every copy.

## What Changes

- A Codex message is identified by the message record the client handed to the model: its id and
  time are always that record's, whether or not a completed item has arrived, and the completed
  item confirms the text only. Words already stored under a completed item's id are recognised as
  the same message, and a difference of evidence alone never makes a message new.
- One `Ledgers` value owns a record's ledger folder: typed members for each file, plus
  `agreement()` and `verify_quotes()`. Literal file names and path tuples leave the callers.
- Delivery decides once which record serves a session (`Served`) and runs each agent's update
  through one interface (`SessionSource.update(record, session, deadline)`); the three `handle_*`
  entry points become payload adapters.
- `install` exposes one `Inspect` behind plan, check and apply; `check.py` no longer imports
  private names from `install.py`.
- `store_questions` moves beside `store_words` in `record`, and the extraction primitives the
  readers share become a public module.
- Items are built from the items ledger (`items_of`), not by rendering the body and parsing it
  back; `parse_body` stays where the input really is Markdown.
- A record answers whether it is in force on a day (`in_force(day)`); the six date tests go.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: a Codex user message carries its own record's id and time in both the paired and
  the unpaired case; the completed item confirms its text.
- `record`: a message whose evidence differs is the same message, and a message stored under a
  completed item's id is recognised from the message record's id.

## Impact

`src/symphron/record/`, `src/symphron/delivery/`, `src/symphron/install/`,
`src/symphron/extraction/` and their tests. No public command, output format or on-disk file name
changes, except that a new Codex message carries the message record's id where it carried the
completed item's id before.
