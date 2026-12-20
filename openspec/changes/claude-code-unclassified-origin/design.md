## Context

Claude Code 2.1.353 writes a user-role record for a message the host injected with
`origin: {"kind": "unclassified"}`. The records inspected carry `turnOrigin: "host_synthetic"`,
`isMeta: true` and `promptSource: "system"`, and their text begins with
`[MESSAGE FROM NON-USER SOURCE - NOT USER INPUT]`; they are a notice that a cross-session message
was not delivered, and a continuation notice after the app was quit. The criteria table in
`criteria/claude-code.toml` is the one place that says what a value of `origin.kind` means, and it
named only `human`, `peer`, `task-notification` and `plugin`; the extraction refuses a record whose
kind is absent, so one such record stops the update of the whole session.

## Goals / Non-Goals

**Goals**

- A session record holding a host-injected message is read to its end instead of being refused.
- The host-injected text is never the person's own words and is left out of the messages.

**Non-Goals**

- No new origin class beyond the three the criteria already use.
- No widening of `checked_versions`: this change adds one row of evidence about one client version.

## Decisions

### The class is `other`

`own` would record a host-injected message as the person's own words, which the repository
forbids: no message is recorded as the person's without evidence of origin. `relayed` would call
it a message another session handed over; the sample is the host's notice about a message, not the
message itself. `pending` would return the host notice as a message the record shows as possibly
the person's; `other` is the class the criteria already give `task-notification` and `plugin`,
whose text the client also produced itself and which the extraction leaves out of the messages and
counts by reason.

### The owner is the criteria file

What a record format means is data, not code. One row in the `[origin]` table names the class, so
the reading of a client version lives beside the other rows it was checked with, and no branch
about a client's vocabulary enters the extraction.

### The run still stops on a kind nobody has checked

A default class would turn a client's new vocabulary into silently mis-classified words. The
refusal stays, and the next unknown kind stops the run as this one did.

## Risks / Trade-offs

- A client may use `unclassified` for a message the person really typed. The class `other` then
  leaves the person's words out of the record rather than misattributing them. The count under
  `origin.kind=unclassified` is carried only in the extraction result (`Extraction.left_out`); the
  hook reads a record through `read_claude_code`, whose `SessionRead` does not carry that count, so
  on the hook path the record is left out without a count in the status.
- `checked_versions` stays `["2.1.325", "2.1.326"]`. Adding `2.1.353` would claim the whole file
  was checked against that client; this change adds one row of evidence, not that claim.
