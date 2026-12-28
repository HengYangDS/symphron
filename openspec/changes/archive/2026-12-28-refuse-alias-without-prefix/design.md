## Context

Alias matching runs only inside the prefix-candidate loop of `_Committed.settle`, so a kind
with `alias` true and `prefix` None can never use an alias. `append` checked only
`kind.alias`, and `_store` forwarded its alias list for any aliasing kind.

## Goals / Non-Goals

**Goals:** no `aliases` argument is accepted where alias matching cannot run.

**Non-Goals:** no change to entry identity, ledger format or valid kinds (`words_kind` sets
both `alias` and a prefix).

## Decisions

- **Append:** refuse `aliases` when `kind is None or not kind.alias or kind.prefix is None`.
- **Store:** forward aliases only when `kind.alias and kind.prefix is not None`.

## Risks / Trade-offs

- None known; no in-repository caller builds a kind with `alias` true and no prefix.
