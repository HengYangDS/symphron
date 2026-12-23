## Context

The terminal-state design deletes the judge sidecar whole, and 0.7.0 did so in code, commands and
guides. A search of `src`, `docs`, `README.md`, `tests` and `openspec/specs` for the judge finds these
two sentences and two tests. The tests stay: they hold that the conventions declare no judge and that
a leftover `[judge]` table in a person's configuration is ignored.

## Goals / Non-Goals

**Goals:** the shipped text and the accepted specification describe only what runs.

**Non-Goals:** any change of behavior; the archived Changes, which are history.

## Decisions

- Both sentences are corrected where they stand, and no check is added that searches for the word:
  the scenario names the complete set of texts read.
- No independent review is asked for: the parsed module is the same with docstrings left out, which
  task 1.1 checks.

## Risks / Trade-offs

- None known beyond the wording itself.
