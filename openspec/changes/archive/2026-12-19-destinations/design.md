# Design

## Context

The record keeps four ledgers beside the body: words, questions, readings and deliveries, all
append-only and hash-chained. The judge sidecar wrote a fifth, `proposals.jsonl`, and the terminal
review wrote a sixth, `reviews.jsonl`; neither changed the body, and a message the person typed
was never accounted for unless an item quoted it. The approved product design makes destinations
the one place that says where a message went: an item of the body, or not a request with a reason
code. Destinations depend on the body's item ids, so they land before the item ledger that will
later become the owner of item ids; the rule and command keep using `parse_body` until then.

## Goals / Non-Goals

**Goals:**

- One destinations ledger per record in which the latest entry for each own typed message is in
  force, and earlier entries stay.
- The acknowledgement rule writes the obvious acknowledgements at the end of a turn, with the
  rule's name and version; anything else is left for the agent.
- A command for the agent to set and list destinations, refusing anything it cannot point at and
  writing nothing on refusal.
- The projection lists new undestined messages without ever displacing an item.
- `record status` counts destined, undestined and rule-decided messages.
- The judge and review path is gone from the code, the commands, the configuration, the specs and
  the guide.

**Non-Goals:**

- The items ledger and the generated body; `record init` still adopts a Markdown body, and item
  ids still come from `parse_body`.
- Binding a restatement to a version by its text; that change follows later and still uses the
  marked form.
- Projection selection by paths (`where`).
- Rewriting any existing ledger, or deleting existing `proposals.jsonl` or `reviews.jsonl`.

## Decisions

**Ledger entry.** Each line is the usual `{"prev", "entry"}` chain entry; the entry is:

```json
{
  "kind": "destination",
  "message_id": "<the word's message_id>",
  "sha256": "<the word's sha256>",
  "to": {"item": "G-1"},
  "by": {"agent": "claude-code", "session": "<session>"},
  "at": "2026-12-19T08:00:00Z"
}
```

`to` is exactly one of `{"item": "<id>"}` and `{"none": "<reason>"}`. `by` is exactly one of
`{"rule": "<reason>", "version": <integer>}` and `{"agent": "<client>", "session": "<id>"}`. The
message's identity is the pair `(message_id, sha256)`; the latest entry for a pair in ledger order
is in force. The ledger is appended without a key: a second entry for a message is a valid new
decision, and rewriting history is never needed.

**Own typed messages.** A word needs a destination when its `source` is `own` and it has no
`control` field. Control answers, relayed words and pending-origin words need none, are not
counted and are not listed. This is the same predicate the state computation already uses.

**Acknowledgement rule.** The conventions' `[destinations]` table holds the closed reason list
(`acknowledgement`, `question`, `answer`), the rule version, the acknowledgement words, the length
limit, the projection's list limit and the excerpt limit. The rule folds all whitespace out of the
text, case-folds it, and matches it against the case-folded word list when its length is at most
the limit. The list was measured read-only on the two real ledgers on this host (2026-12-14
figures: 2,026 own typed messages, 413 matching the list chosen, of which `继续` 247, `继续推进`
143, `好的` 13, `同意` 3, `对` 2, `好` 2, `继续做下一件` 2, `可以` 1). The list is tentative; a
message wrongly judged is corrected by setting a further destination, whose later entry is in
force.

**Enable mark.** Beside the destinations ledger, `destinations.json` holds `{"after": N}`, the
number of words entries the ledger held when destinations were first enabled for the record. The
hook writes it before storing a turn's words; the destination commands write it on their first
run. A word at index below `after` is older backlog: it is counted and named by the count line,
never listed one by one. Without a mark, every word is older.

**Projection section.** After the precedence line and before `## Basis`, the projection shows
`## No destination yet` when there is something to show: a summary line with the count and the
`destination set` command, one line per listed message (most recent, up to the limit, each with
the message id, client, time in the host's local time and an excerpt), a line naming the earlier
new messages over the limit and the `destination list` command, and the backlog line with its
count and the same command. The body is fitted to the budget exactly as today with no section;
the section is then added only in the room that is left, first in full, then as the summary and
backlog lines alone, and omitted when even that does not fit. An item is therefore never
shortened or cut for the section, and the header's counts still describe the body only.

**Commands.** `symphron destination set` takes `--record`, `--message`, one of `--item` and
`--none`, `--agent` and `--session`; it looks the message up among own typed words, takes its
`sha256` from the stored word, checks the item against `parse_body` and the reason against the
conventions, then appends. `symphron destination list` takes `--record` and `--limit`, marks the
record if unmarked, applies the rule, then prints the remaining undestined own typed messages
oldest first. Both name the record; a record whose config entry is unknown or expired is refused.

**Hook placement.** `_update` marks the record before reading, and applies the rule after `work`
returns, inside the same status write. A failure of the rule is recorded as the update's failure;
the words the update stored stay stored.

**Deletion.** `delivery/judge.py`, `delivery/review.py` and `extraction/context.py` are deleted
whole, with the `after` parameter of `_update`, the judge branch of the Claude Code `Stop`
handler, the review waiting line of `_context`, the `proposal_error` branch of the status line,
the `proposals` command, `[judge]` in conventions, `JudgeFault` and `judge()` in the config
reader, and their tests. `docs/en/guide.md`, `docs/zh/guide.md`, `README.md` and
`docs/en/README.md` lose the judge section and the word "proposals" in their guide pointers.

## Alternatives considered

- **Keep the judge sidecar beside destinations.** Rejected: the sidecar's proposals were never
  applied, so keeping it leaves two ledgers for one question and an external model call in the
  turn-end path. The rule plus the agent's command answers the same question with local data.
- **Store the destination on the words entry.** Rejected: words are never rewritten, and a later
  destination for the same message must not rewrite the earlier one. A separate append-only
  ledger gives latest-wins without touching words.
- **Cut the backlog by message timestamp instead of an entry count.** Rejected: timestamps come
  from the client and vary in format; a count of words entries is exact and needs no parsing.

## Risks / Trade-offs

- The acknowledgement word list may mark a short message that was a real request as not a
  request. The agent can still set a destination later; the later entry is in force.
- New messages' first destination rests on the rule or the agent. The projection section is the
  only reminder that one is missing, so a failing projection hides it.
- Old messages are listed only by count; backfill is a manual command. The count is visible in
  both the projection and `record status`.

## Migration

No ledger changes format. On the first turn end or destination command after the upgrade the
record gets its mark; messages already stored count as backlog. Existing `proposals.jsonl` and
`reviews.jsonl` remain on disk; the product no longer reads or writes them.
