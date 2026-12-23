## Context

`serving` refused every session that two records claim, because "nothing in the file says which". For a
session that one of them names, the file does say it: the person wrote that id into that record.

## Goals / Non-Goals

**Goals:** a session that two records would serve is served by the one that names it, and nobody has to end a
record to restore it.

**Non-Goals:** overlapping scopes, which stay a fault of the configuration.

## Decisions

- **The id says more than the directory.** This is the rule by which a named chat already stands beside a
  scope. A record that names sessions and has a scope of its own is narrowed to them as before: it serves them
  inside that scope alone, and outside it the other record does.
- **The other record reads the session no more.** An update also continues the sessions its record read
  before. It leaves out those that another record in force names, so what is said there is stored once. A
  session that works outside the naming record's own scope is still stored by the record that serves it, at
  its own turns.

## Risks / Trade-offs

- What is said in such a session goes to the record that names it alone, and the other record is not shown
  there. Whoever wants the wider record takes the id out of the narrower one, or ends it.
- A session that the narrower record names only by its conversation cannot be told from its file. If the wider
  record read it before, it goes on reading it. Naming the session id as well ends that, as the guide advises.
- A client that another session of the client started inherits that session's conversation id. On macOS the
  hook tells such a client apart; elsewhere it cannot, and a record that names the conversation serves it, as
  it already did outside every scope.
