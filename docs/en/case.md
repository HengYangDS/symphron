---
subject: docs:en:case
role: tutorial
state: canonical
relations:
  part_of: docs:en
---

# A worked case: one instruction, from the words to the work

Ning maintains a small order service and works with Claude Code and Codex. The person, the service and every word below are invented. The projections are what Symphron printed for this case's record and ledgers, with the record's path shortened.

Ning has installed Symphron and listed the current Claude Code session in the record's configuration.

## 1. The words

On Monday morning Ning writes, in two prompts:

> Until 2.0, don't break the public API.

> Add paging to the order list.

At the end of each turn Symphron stores the message verbatim. Ning asks the agent to add both to the record. The agent writes the items into a Markdown body and declares the record with `symphron record init`, which imports the body once into the items ledger and regenerates it:

```markdown
## Constraints

### C-1 · constraint · active

- Words: 「Until 2.0, don't break the public API.」
- Reading (inference, likely): Until 2.0 ships, no response field is removed, renamed or changes type; new fields may be added.
- Relations: limits T-1.

## Tasks

### T-1 · task · active

- Words: 「Add paging to the order list.」
- Relations: limited by C-1.
```

## 2. The first projection

On Ning's next prompt the agent receives:

```text
Record ~/notes/record.md (sha fe58ec91); 2 items, 0 shortened, 0 cut. Basis is the person's verified words and confirmed readings; act on it. To confirm: act only in ways that can be undone. Read the body for anything shortened or cut.
Precedence when items conflict: an item the person has explicitly withdrawn or replaced no longer counts; among the rest, a decision not to reopen and any safety or credential boundary come first, then the later of two of the person's words, then goals over tasks.
## Basis
- T-1 task: 「Add paging to the order list.」 ⊘C-1
- C-1 constraint: 「Until 2.0, don't break the public API.」
## To confirm
- C-1 reading (not restated): Until 2.0 ships, no response field is removed, renamed or changes type; new fields may be added.
```

Both quotes were found verbatim in Ning's stored messages, so they are basis. The reading is the agent's own and has not been shown to Ning, so it waits under "To confirm". `⊘C-1` marks T-1 as limited by C-1. The two header lines are the same in every projection and are left out below.

## 3. A correction

Before it changes the shape of any response, the agent asks through Claude Code's question control:

> I read this as: [C-1 v1] Until 2.0 ships, no response field is removed, renamed or changes type; new fields may be added. Is that right?

Ning does not pick Confirm or Reject, and types instead:

> Renaming is fine if the old name keeps working until 2.0.

That answer is neither a confirmation nor a rejection, so version 1 is corrected. The next projection keeps Ning's words and drops the corrected reading:

```text
## Basis
- T-1 task: 「Add paging to the order list.」 ⊘C-1
- C-1 constraint: 「Until 2.0, don't break the public API.」
## To confirm
```

The agent adds Ning's answer to C-1's words (it was stored as Ning's reply in the control, so the quote verifies) with `symphron item change` and rewrites the reading with `symphron item read`; Symphron appends the new versions and regenerates the body:

```markdown
- Words: 「Until 2.0, don't break the public API.」 「Renaming is fine if the old name keeps working until 2.0.」
- Reading (inference, likely): Until 2.0 ships, no response field is removed or changes type; a field may be renamed only if the old name keeps returning the same value.
```

Symphron stores the new text as version 2 on the next prompt, and the agent restates it in plain text:

> I read this as: [C-1 v2] Until 2.0 ships, no response field is removed or changes type; a field may be renamed only if the old name keeps returning the same value.

Ning's next message is "Yes." It is the first message after the agent restated one item, and it begins with a confirming phrase, so version 2 is confirmed:

```text
## Basis
- T-1 task: 「Add paging to the order list.」 ⊘C-1
- C-1 constraint: 「Until 2.0, don't break the public API.」「Renaming is fine […]」
- C-1 reading (confirmed): Until 2.0 ships, no response field is removed or changes type; a field may be renamed only if the old name […]
## To confirm
```

The projection keeps quotes and readings short; `[…]` marks a cut, and the full text stays in the body.

## 4. A compaction

In the afternoon the session's context fills and Claude Code compacts it. When the session starts again, Symphron returns the same projection, with a line saying that earlier projections in the conversation are replaced.

Paging needs a total count. The response already has `total`, and the agent would rather call it `count`. C-1's confirmed reading is in the basis, so the agent adds `count` and keeps `total` returning the same value.

## 5. Another agent

Ning opens Codex to review the change, takes the new session's id from its transcript's file name (the id at the end of `rollout-<time>-<id>.jsonl`), and adds it to the record:

```toml
[[record]]
sessions = ["<Claude Code session id>", "<Codex session id>"]
```

On Ning's first prompt in Codex, Symphron delivers the same projection. In the diff, Codex finds a helper that drops the field `legacy_ref` from list responses. With C-1 in its basis, Codex points to C-1 and proposes keeping the field rather than passing the change.

## What the case shows, and what it does not

- Words are basis only when they are found in Ning's stored messages; a reading is basis only once Ning has confirmed it.
- A correction takes the old reading out of the projection at once; the new reading waits for its own confirmation.
- A compaction or a switch of agent changes nothing in what is delivered, because both read the same record.
- Not shown here: approving a hard-to-undo action, Hermes, and a long record cut to its budget.
