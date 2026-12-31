## Context

C-48 moves every governed repository's pinned third-party supply to its latest stable release,
respecting the 24-hour release age (R-1). Symphron's pinned tools (mise) are current; its
`uv.lock` holds coverage 7.18.0 and 7.18.1 is admitted by the repository's release-age setting.

## Goals / Non-Goals

Goals: refresh the one stale locked package with `uv lock --upgrade`. Non-goals: changing tool
versions, the ETHOS pin, or any source code.

## Decisions

- Refresh with `uv lock --upgrade` under the repository's own uv configuration, so the declared
  release-age setting is applied by uv itself.

## Risks / Trade-offs

None material: a patch bump of a test-coverage tool only.
