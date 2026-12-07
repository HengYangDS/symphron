## Context

The lockfile was last written while the project still read `0.0.0`. The release moved the manifest and `VERSION` to `0.1.0`, and the behavior gate syncs with `--locked`, which fails on that disagreement instead of silently re-resolving.

## Goals / Non-Goals

**Goals:**

- `uv sync --locked --offline` succeeds at the lane head.

**Non-Goals:**

- Any change to dependency versions or to the dev group.

## Decisions

- Run `uv lock --offline`, so the lockfile takes only the project version from the manifest and resolves nothing new.

## Risks / Trade-offs

- None material: the lockfile diff is the project's own version line.
