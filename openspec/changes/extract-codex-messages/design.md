## Context

`task_started` carries `turn_attribution.turn_trigger`. In five days of logs on one machine: `composer` on turns started from the desktop input box, `queue` on turns started by a message another agent queued, `exec` on scripted runs, `goal` on goal continuations, and `send_user_message_async_question` twice. `session_meta.source` names the kind of thread; the client's source code (tag `rust-v0.170.0`) gives its values: the plain strings `cli`, `vscode`, `exec`, `mcp`, `unknown`, and the tagged values `custom`, `internal` and `subagent`.

## Decisions

- **The log gives clues, not evidence of the person.** The trigger is a free string that the client starting a turn declares; nothing validates it. A message accepted while a turn runs keeps that turn's label, and a sub-agent's turn inherits its parent's. No per-message field found says who wrote the text. So every message is origin pending, and the person confirms it, which is the exit the record format already has. Recording input-box turns as own words was tried on 2026-11-19 and reviewed on 2026-11-20 by two reviewers: one agreed under seven conditions, one disagreed. It is withdrawn.
- **Any trigger is kept by name.** A missing or new trigger is not an error, because origin pending is the safe class; an unknown thread source is an error, because it decides whether the whole thread is read.
- **Scripted threads are pending, not left out.** Their prompts may be the person's own; the person decides, and the thread source is shown as a clue.
- **The first header identifies the thread.** A sub-agent's log repeats the header of the thread whose history it copied, and each copied record carries `metadata.inherited_user_message`. Reading the last header, and reading copied records as messages, counted six messages twice in the logs of 2026-11-16 to 11-20. A second header in any other log has not been observed and stops the run.
- **A message is read from the record handed to the model, checked against the completed item.** The two records are redundant statements of one fact; they are compared, and a difference is an unknown format, not something to resolve by preferring one. A message with no completed item is returned and says so; none occurs in the observed logs.
- **A later message of a turn says it is not the first.** The trigger was declared when the turn started, so it describes the first message only.

## Risks / Trade-offs

- Every message a person types into Codex needs the person's confirmation before it counts as own words → the list of pending messages shows the clues, and one answer can confirm a whole thread.
- If own words at once are wanted later for input-box turns, the reviewers' conditions apply: only the first message of a turn, only a plain `vscode` thread, only a client version the criteria were checked against, both records present, and the evidence saying "declared by the client". A client that declares `composer` for text a program wrote cannot be told apart from the log.
- A thread the person forked has not been observed; its log would stop the run at the second header until its shape is checked.
