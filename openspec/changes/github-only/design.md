# Design

## Context

`.ethos/release.toml` declares two publication peers: `gitlab` (`organization_collaboration`) and
`github` (`public_distribution`). Both forges hold the same branches and tags. The person decided
that symphron keeps only the GitHub side. ETHOS reads peers from this table alone; a peer it no
longer finds is neither probed nor pushed.

## Goals / Non-Goals

**Goals:**

- One declared peer, the public GitHub repository, so publication derives one target.

**Non-Goals:**

- Archiving or deleting the GitLab project. That is a forge action outside the repository.
- Branch protection on the forge. `[protected_refs]` keeps declaring `main` and `dev`; the forge
  enforces it through its own settings, which are not tracked here.

## Decisions

- Remove the `gitlab` peer rather than keep it under another role. A peer that is declared is
  probed and pushed on every publication; keeping one the person has dropped would make every
  landing depend on a forge no one uses.
- Keep `[protected_refs]` and `[release]` as they are. Dropping a peer changes where the branches are
  published, not their roles.
- The checkout's `gitlab` remote is local configuration, not a tracked file; it is removed after this
  change lands, so no ETHOS operation finds a remote that the declaration no longer names.

## Risks / Trade-offs

- The GitLab copy stops receiving new commits and falls behind → acceptable by the person's
  decision; it stays readable until someone archives it.
- A reader with only GitLab access loses current updates → the GitHub repository is public, so every
  such reader can read it there.
