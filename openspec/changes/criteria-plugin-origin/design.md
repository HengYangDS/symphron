## Context

A Claude Code record of a plugin's slash command carries
`origin: {"kind": "plugin", "name": "<plugin>"}` on two user-role records: the command itself
(`<command-name>/<plugin>:<command>:<name></command-name>`) and the text the client puts in front
of it. The criteria table in `criteria/claude-code.toml` is the one place that says what a value of
`origin.kind` means, and it named only `human`, `peer` and `task-notification`; the extraction
refuses a record whose kind is absent, so one such record stops the update of the whole session.

## Goals / Non-Goals

**Goals**

- A session record holding a plugin's command is read to its end instead of being refused.
- The plugin's text is kept verbatim with its provenance and is never the person's own words.

**Non-Goals**

- No new origin class beyond the three the criteria already use.
- No widening of `checked_versions`: this change adds one row of evidence about one client version.

## Decisions

### The class is `other`

`own` would record a plugin's command and the text it injects as the person's own words, which the
repository forbids: no message is recorded as the person's without evidence of origin. `relayed`
would call it a message another session handed over, which it is not. `other` is the class the
criteria already give `task-notification`, whose text the client also produced itself and which the
extraction keeps verbatim with its provenance and counts.

### The owner is the criteria file

What a record format means is data, not code. One row in the `[origin]` table names the class, so
the reading of a client version lives beside the other rows it was checked with, and no branch
about a client's vocabulary enters the extraction.

### The run still stops on a kind nobody has checked

A default class would turn a client's new vocabulary into silently mis-classified words. The
refusal stays, and the next unknown kind stops the run as this one did.

## Risks / Trade-offs

- A client may use `plugin` for a message the person really typed. The class `other` then leaves
  the person's words out of the record rather than misattributing them, and the count under
  `origin.kind=plugin` makes the omission visible.
- `checked_versions` stays `["2.1.325", "2.1.326"]`. Adding `2.1.345` would claim the whole file was
  checked against that client; this change adds one row of evidence, not that claim.
