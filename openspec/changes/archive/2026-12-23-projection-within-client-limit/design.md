## Context

The limit is the client's, documented in its hooks reference and seen in session records of client
2.1.355: a delivery of 9,921 characters arrived whole, and one of 26,054 arrived as a preview.

## Goals / Non-Goals

**Goals:** the counts in the projection's header and in the delivery log are true of what the agent
sees.

**Non-Goals:** a limit for Codex or Hermes, where none has been observed.

## Decisions

- The limit is data in the client's criteria file, as every fact about a client is. A client whose
  criteria state none keeps the record's budget.
- The hook applies it, not `record init` or the reading of the configuration: one record can serve
  several clients, and only the hook knows which one it writes for and which lines surround the
  projection.
- The budget is lowered, not refused. A hook never blocks a turn, and a shortened projection that says
  so is worth more than a preview.

## Risks / Trade-offs

- Items that are never cut can exceed the limit by themselves. The header and the message to the
  person then say that the projection is over budget, as they do today, and the model sees a preview.
  The saved file then holds the shortened projection, not the whole one.
- The client's documentation does not say how it counts characters. The product takes the larger
  count, UTF-16 units, so a text with emoji is fitted once more when it needs it.
- The status line has no cap, so a very long one leaves less room for the projection.
