## Context

The two Minor findings come from the independent review of `close-eighth-audit-review-notes`.

## Goals / Non-Goals

**Goals:** close both findings with a failing test each; keep the full suite and
`mise run check` green.

**Non-Goals:** no new feature and no change to the redaction semantics.

## Decisions

- For a redirection token that is exactly an operator, its next word is the target whether it
  names a file or a file descriptor; `>&` and `<&` join the operators that consume it. The
  attached form (`2>&1`, `>/tmp/log`) is still one token and consumes only itself.
- The redaction matcher keeps its literal-jump search and adds two cheap exact prunings: a
  pattern that starts (ends) with a literal fixes that literal at the start (end) of any
  common text, so two different literals there prove no common text; adjacent wildcards and
  empty literals are normalized on entry so `_compatible` is total.

## Risks / Trade-offs

- The pruning only removes searches that could not succeed; existing brute-force comparisons
  stay the reference in the tests.
