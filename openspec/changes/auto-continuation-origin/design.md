## Context

See proposal.md — Why. The criteria table `[origin]` in `src/symphron/criteria/claude-code.toml`
maps each `origin.kind` the client writes to a class: `own`, `relayed` or `other`. The extraction
reads `origin` before it looks at `turnOrigin`, so a kind missing from the table stops the run even
when `turnOrigin` already marks the turn generated.

## Goals / Non-Goals

- Goal: a record the client writes for a turn it started itself is read, left out of the person's
  words, and counted.
- Non-goal: accepting origin kinds in general. A kind the criteria do not name still stops the run,
  so a new client behaviour is a decision someone makes, not a silent pass.

## Decisions

- **Name the kind in the criteria rather than fall back to `turnOrigin`.** Decided because the
  table is the one place that says what the client's kinds mean; a fallback would let any unnamed
  kind through whenever a record also carries a generated `turnOrigin`, and the evidence for the
  class would be split across two readers.
- **Class `other`, not `pending`.** Decided because the record states its own origin and the client
  marks it generated; a pending class would put client-started turns in front of the person as
  words of unknown sender.
- **Leave `checked_versions` alone.** A checked version is a claim about the whole file; one row of
  evidence for one kind does not establish it.

## Risks / Trade-offs

- The kind name is the client's, and it can change → the next unnamed kind stops the run with a
  named error, which is the intended failure mode, and this Change is the template for the row.

## Migration Plan

None: criteria are data, read on the next run. A record whose update failed is read from its cursor
on the next turn.
