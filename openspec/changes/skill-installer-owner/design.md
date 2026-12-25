## Context

`STANDARD.md` in `agent-skills` (2026-12-25) names product-bundled skills written by the product's
own installer (`Symphron, Hindsight`): the installer owns the folders it writes into each harness
root, the library neither duplicates nor deploys them, and the consistency audit accepts the
unmanaged finding by that owner. The same day `tools/skills-consistency.json` accepted
`unmanaged:claude_code:symphron-*`, `unmanaged:codex:symphron-*` and
`unmanaged:hermes:symphron-*`.

## Goals / Non-Goals

- Goal: a reader of the Symphron guide knows the two installed skill folders belong to
  `symphron install`, and that no other tool deploys, duplicates or edits them.
- Non-Goal: no change to install behaviour, file layout or command output.

## Decisions

- Add one sentence to the existing paragraph on the installed skills in both guides, rather than a
  separate section, so the ownership sits beside the behaviour it explains.

## Risks / Trade-offs

- The guides say no skills manager deploys or edits the two folders; if a later change moves the
  skills into the library, the sentence and the `agent-skills` STANDARD.md row change together.
  The statement describes the current ownership and does not stop another tool from writing there.
