## Context

The paradigm judges the grant's public entry: while `LICENSE` is tracked, `README.md` must link it by a relative destination that resolves to `LICENSE`. The first release already carries the MIT grant, and the link is the only missing piece.

## Goals / Non-Goals

**Goals:**

- The paradigm reports no `license-entry` gap at the lane head.

**Non-Goals:**

- Any other README change, and any change to the grant itself.

## Decisions

- Link from `README.md`, the entry the paradigm reads, in a short License section. Adding another entry file would not satisfy the check.

## Risks / Trade-offs

- None material: the edit adds prose and one relative link, and the proof's paradigm gate reads both files.
