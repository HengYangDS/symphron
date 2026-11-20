## Context

`task_started` carries `turn_attribution.turn_trigger`, a label the client that starts a turn declares. In four days of logs on one machine: `composer` on turns started from the desktop input box, `queue` on turns started by a message another agent queued, `exec` on scripted runs, `goal` on goal continuations, and an identifier-like value twice.

## Decisions

- **The label is evidence of the channel, not proof of the person.** It separates honest channels from each other. The recorded evidence therefore says "declared by the client", so that a reader of the record knows what the claim rests on.
- **Only listed triggers make own words; everything else is pending.** An unlisted or missing trigger is not an error, because pending is the safe class; an unknown thread source is an error, because it decides whether the whole thread is interactive.
- **Scripted threads are pending, not left out.** Their prompts may be the person's own; the person decides, and the list shows the thread source as a clue.
- **A message is read from the record handed to the model, checked against the completed item.** A turn that is aborted after the message was sent writes no completed item, so reading completed items alone loses the message (6 of 144 in the logs of 2026-11-16 to 11-20). The two records are redundant statements of one fact; they are compared, and a difference is an unknown format, not something to resolve by preferring one.

## Risks / Trade-offs

- A person's own follow-up queued while a turn runs may carry `queue` and stay pending → it is shown to the person for confirmation rather than lost.
- A client could declare `composer` for a message a program wrote → stated in the evidence text; to be reviewed with the agent-runtime and independent reviewers before the list of own triggers is treated as settled.
