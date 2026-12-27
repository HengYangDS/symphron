## Context

`append` builds `EntryKind(key, same=...)` from `key=` with `alias` left false, and checks
`aliases` only against `kind is None`. `same=` without `key=` has no kind to attach to.

## Goals / Non-Goals

**Goals:** no argument accepted by `append` is silently ignored; the refusal test proves no
directory or file is created.

**Non-Goals:** no change to entry identity, ledger format or real callers.

## Decisions

- **Aliases:** refuse `aliases` when `kind is None or not kind.alias`; a kind built from `key`
  does not alias, so it refuses aliases too.
- **Same:** refuse `same` when both `kind` and `key` are None.
- **Test path:** `BatchDuplicates.path` lives under a `sub` directory; the refusal test checks
  that this parent does not exist afterwards.

## Risks / Trade-offs

- None known; no in-repository caller passes `key` with `aliases` or `same` alone.
