# Design

## Context

The three findings touch three separate owners: the installer reader, the mise toolchain verbs
and the two guides. Each fix is small and independent.

The ETHOS static gate runs `ruff check --isolated --no-cache --ignore-noqa --output-format json
--line-length 100 --target-version py314 --select E,F,B,I,UP <paths>` with the `ruff` bundled in
its runtime, 0.17.6. The host also has Homebrew `ruff` 0.17.8, outside the repository's toolchain.
Running `ethos prove --gate static --execute` alone does not work for the check: the repository
declares two code correctness gates, so a partly run proof is blocked as
`quality_obligation_unproven:behavior` and the command costs about twelve seconds.

## Goals / Non-Goals

**Goals:**

- A broken hook entry refuses the file in `plan`, `check` and `apply`.
- `mise run check` fails on a lint finding by itself, without a proof run, using a pinned tool.
- Both guides name the line and column suffix the resolver removes.

**Non-Goals:**

- No change to the five Symphron hook entries or to the events they belong to.
- No new `pyproject.toml` tool configuration: the lint rule set lives in the `check` task, as
  the gate's rule set does in ETHOS.
- No change to the prompt path resolver, which already removes the suffix.

## Decisions

- **Ruff is a locked mise tool at 0.17.6.** The version equals the one the ETHOS static gate
  bundles, so the check and the gate report the same findings. The `check` task passes the gate's
  rule set and `--isolated` explicitly, so ambient configuration cannot change the policy.
  `mise lock ruff` adds its entry to `.config/mise/mise.lock`, which holds the three supported
  platforms.
- **The lint step runs before the suite.** A lint finding is the cheapest failure and should stop
  the check first.
- **`_commands` raises on the first unreadable hook entry.** The event's name stays out of the
  message; the caller already reports the document as unreadable, and the existing faults for a
  matcher group without a `hooks` list use the same shape of message.

## Risks / Trade-offs

- `mise lock ruff` reaching an upstream without network fails; the change then waits for the locked
  `ruff` entry instead of falling back to the host binary.

## Migration Plan

None. The lockfile regeneration is part of the change; a checkout runs `mise install --locked`.
