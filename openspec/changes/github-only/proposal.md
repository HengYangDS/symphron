## Why

The repository is published to two forges: the organization's GitLab as `organization_collaboration`
and GitHub as `public_distribution`. The person has decided that symphron keeps only the GitHub
side. Both forges hold the same branches and tags, so the GitLab peer carries nothing of its own,
and every landing pays for a second push and a second publication target.

## What Changes

- `.ethos/release.toml` declares one publication peer, `github`, with the role
  `public_distribution`. The `gitlab` peer is removed.
- `[protected_refs]` and `[release]` are unchanged: `main` and `dev` stay protected and `main`
  still mirrors `dev`.
- Nothing in the package, its behavior, its tests or its version changes.

Out of scope: the GitLab project itself, which this change neither archives nor deletes, and the
forge settings, which are not tracked files.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the declaration names one peer, the public GitHub repository.

## Impact

- `.ethos/release.toml` and the `publication` specification only. No runtime code, test, version or
  changelog entry.
