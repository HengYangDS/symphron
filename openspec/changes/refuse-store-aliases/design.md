## Context

After `refuse-alias-without-prefix`, `_store` passes aliases to `append` only when
`kind.alias and kind.prefix is not None`, so a caller that passes aliases for another kind
gets them dropped instead of refused. `store_words` is the only caller that passes aliases
and it uses `words_kind`.

## Goals / Non-Goals

**Goals:** no alias list is silently dropped inside `_store`.

**Non-Goals:** no change to `store_words` or `store_questions`, which pass aliases only with
`words_kind` or not at all.

## Decisions

- **Store check:** raise `ValueError` at the top of `_store` when `aliases is not None` and
  the kind does not set `alias` with a `prefix`.
- The two `if entries:` blocks in `_store` merge so the file stays within the 500-line
  limit.

## Risks / Trade-offs

- None known; the only callers today pass `words_kind` with aliases or no aliases.
