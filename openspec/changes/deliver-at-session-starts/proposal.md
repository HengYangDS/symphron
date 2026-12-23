## Why

The hooks put the whole projection in front of the model on every prompt. In a long session the same
text is repeated many times, and a record of any size no longer fits what the client shows, so items
are left out each time. Decisions are never cut, so what is left out first is the open work: tasks,
then goals.

## What Changes

- Claude Code and Codex receive the projection on the first prompt of a session and when a session is
  resumed, cleared (Claude Code), compacted or forked.
- A later prompt adds only what is new for that session: a ledger update that failed, the session's
  own typed messages without a destination, and the items changed since its last delivery. With
  nothing new it adds nothing.
- Over its budget the projection gives up decisions first, then goals, tasks and constraints, and the
  older before the newer within a level. Only questions are never cut.
- The projection quotes only the session's own messages without a destination and counts the others.
- `symphron install` registers `clear` among Claude Code's session starts.

Out of scope: Hermes, whose hook text lasts one turn, keeps its projection on every turn; a path named
in a later prompt no longer brings items that the session's directory does not select.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: when each client receives the projection, and what a later prompt adds.
- `record`: which items the projection gives up first.

## Impact

`src/symphron/delivery/`, `src/symphron/record/view.py`, `src/symphron/record/destinations.py`,
`src/symphron/conventions.toml`, `src/symphron/install/install.py`, their tests, the guides and
`CHANGELOG.md`. After installing, `symphron install --apply` updates Claude Code's one matcher;
Codex's entries do not change, so its trust stands.
