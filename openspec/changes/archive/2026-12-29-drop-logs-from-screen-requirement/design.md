## Context

The screen specification's last requirement still names logs after the logging requirement was
removed. The shape test it describes checks only `print`, `sys.stdout.write` and
`sys.stderr.write`.

## Goals / Non-Goals

**Goals:** the specification names no logging artifact.

**Non-Goals:** no code or test change.

## Decisions

- Replace the requirement text through a `MODIFIED Requirements` delta; its scenarios stay
  unchanged.

## Risks / Trade-offs

- None; no code reads the wording.
