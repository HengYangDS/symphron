## Why

A session that one record names and whose directory lies in another record's scope is claimed by both. The
hook takes that for a fault: it shows no record there and stores nothing, until the person ends one of the
two. When the scope of one record was widened to a whole home folder, two sessions that an older record
named were cut off that way, and no check of the configuration can see it, because the file alone does not
say where a session works.

The check also tells how to trust a new entry in Codex, but not where. In a folder that Codex did not trust
yet, version 0.180.0 closed after the folder was trusted, and the approval of the entry was not kept.

## What Changes

- Of two records that would serve a session, the one that names it, by its id or its conversation's, serves
  it. Two records that both name it are a fault, as before.
- A record no longer continues a session that it read before and that another record in force now names.
- The hint on Codex's trust says to start it in a folder that it already trusts.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: which of two records serves a session.
- `delivery`: which sessions an update continues.
- `install`: where the person trusts an entry.

## Impact

- `config.py`, `hook.py`, `cli.py`, `trust.py`, their tests, both guides and `CHANGELOG.md`.
