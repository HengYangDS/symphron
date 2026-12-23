## Context

An item command refuses when the body differs from the ledger's text, names the differing lines and
points to `symphron record render`. That command is the one path that discards a hand edit.

## Goals / Non-Goals

**Goals:** no text a person or an agent wrote is lost by a command of the product, and an agent learns
the right way to change an item where it already looks.

**Non-Goals:** merging a hand edit into the ledger, and pruning kept files.

## Decisions

- The replaced bytes are kept as `body.replaced-<first 12 digits of their SHA-256>.md` beside the
  ledgers. The name follows the content, so repeating the command keeps one file and two different
  edits never overwrite each other. The bytes are kept as they are, UTF-8 or not.
- The file is written before the body is replaced. When it cannot be written the command refuses and
  the body stays.
- Refusing to render over an edit until a flag is given was considered. It would add an option and
  still lose the text once the flag is used.
- The instruction stands in the projection's header, not in the convention text. The header reaches
  exactly the sessions that a record serves, at every prompt, and needs no reinstallation of the
  convention in the clients.

## Risks / Trade-offs

- An edit saved in the moment between the comparison and the replacement is still lost: an editor
  does not take the ledger's lock.
- The header grows by one sentence, which counts against every record's budget.
- Kept files stay until the person removes them. They hold the person's words, in the folder that
  already holds them.
