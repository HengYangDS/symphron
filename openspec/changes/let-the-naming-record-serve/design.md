## Context

`serving` refused every session that two records claim, because "nothing in the file says which". For a
session that one of them names, the file does say it: the person wrote that id into that record.

## Goals / Non-Goals

**Goals:** a session is served by the record that names it, and nobody has to end a record to restore it.

**Non-Goals:** overlapping scopes, which stay a fault of the configuration.

## Decisions

- **The id says more than the directory.** This is the rule by which a named chat already stands beside a
  scope. A record that names sessions and has a scope of its own is narrowed to them as before.
- **No new check.** With the rule there is nothing left to warn of.

## Risks / Trade-offs

- What is said in such a session goes to the record that names it alone, and the other record is not shown
  there. Whoever wants the wider record takes the id out of the narrower one, or ends it.
