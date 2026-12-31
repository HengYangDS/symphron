## Context

The three findings of the independent review of `ninth-audit-fixes` are recorded with their
scenarios and smallest fixes in `build/evidence/ninth-audit-fixes/review.md`. The recorded
behaviors are in `openspec/specs/record/spec.md` (typed rejection after a restatement),
`openspec/specs/install/spec.md` (uninstall restores what a run changed) and
`openspec/specs/record/spec.md` applicability (prompt path tokens with surrounding punctuation
dropped).

## Goals / Non-Goals

**Goals:** fix each Minor finding with a test that fails before the fix; keep the full suite and
`mise run check` green.

**Non-Goals:** no other behavior change in the touched modules and no change to ledger formats.

## Decisions

- The reject branch iterates over the bound restatements only (`keys - {None}`) as the ninth
  audit report's smallest fix states; the `None in keys` guard stays on the confirmation branch.
- The symlink guard checks `item.get("link") is False`: manifests written by this release carry
  an explicit boolean, while an older manifest's missing key cannot tell a symlink introduced
  after apply from one present before it, so it keeps the previous follow-the-link restore.
- In `_prompt_paths`, a run of three or more trailing dots is stripped as an ellipsis before the
  `..` parent guard; `..`, `/..` and `./..` keep their parent meaning as before.

## Risks / Trade-offs

- An old manifest can still follow a symlink introduced after apply; that is the pre-change
  behavior and only new manifests gain the refusal.
- `src/...` now resolves to the `src` directory (trailing `/` after the ellipsis is dropped) as
  it did before the ninth audit change.
