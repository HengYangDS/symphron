## Context

These fixes amend the archived `fourth-audit-fixes` change after independent review. The
existing change docs describe the intended behavior; this change corrects the implementation
of that behavior.

## Goals / Non-Goals

Goals: fix the behavior defects the independent review found in `fourth-audit-fixes` without
changing the accepted behavior. Non-goals: new capabilities or specification changes.

## Decisions

- A cursor in replay carries `replay` (which walkers are rebuilt) and `progress` (the byte the
  replay stopped at), so an interrupted replay resumes instead of starting over. The stored
  boundary stays in `stored`; `offset` stays at the boundary until the suffix is read, so the
  caller never sees it move back.
- Replaying from byte 0 starts the question walker with an empty state; the prefix rebuilds
  its marks and held calls. A 0.10.5 cursor has a `seen` key with no marks, so a stored
  boundary and an empty `seen` also start a question replay.
- Hermes uses one wrapper check for comparing, choosing and labelling a steer copy.
- `_typed_user_turn` normalizes a queued attachment the same way the words walker does.

## Risks / Trade-offs

- Cursor JSON gains two fields; `Cursor.from_dict` defaults them for older cursors.
