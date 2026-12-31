## Context

The review report `build/evidence/close-ninth-audit-review-notes/review.md` records two
non-defect observations on `close-ninth-audit-review-notes`. The record spec's typed
confirmation scenario ("A typed confirmation that cannot be bound to one version") and the
install spec's uninstall restore rule govern the behavior.

## Goals / Non-Goals

**Goals:** pin the mixed-turn confirmation behavior with a test; close the old-manifest symlink
risk for files the run created; strengthen the old-manifest restore test.

**Non-Goals:** no change to the confirmation rule itself and no new manifest fields.

## Decisions

- The confirmation rule stays as the spec states it: every restatement in the turn must name a
  stored version, so a turn with an unbound restatement confirms nothing. A test records it.
- For a manifest without a `link` key, a file the run created (`before_exists` false) cannot
  have been a symlink the run wrote through, except a dangling one; a symlink there now is
  refused as `mismatch`. A file that existed before the run may have been a dotfiles symlink
  and keeps the follow-the-link restore.

## Risks / Trade-offs

- An old manifest for a pre-existing file still follows a symlink swapped in after apply; that
  case cannot be told from a pre-existing dotfiles link without the `link` field.
- A dangling symlink present before an old-manifest run is now reported `mismatch` instead of
  having its target removed.
