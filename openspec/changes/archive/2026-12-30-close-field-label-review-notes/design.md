## Context

Review notes from `relax-field-label-check`: the read-side check was relaxed to tolerate
existing colon labels, but import still applied the write-side `label_reads_back`, a grammar
collision was left latent, and the reason for the relaxation lived only in the archived design.

## Goals / Non-Goals

**Goals:** import and read accept the same labels; a label that the body grammar would read as
a field of another meaning is refused; the read-side choice is recorded in code.

**Non-Goals:** no change to `parse_body` or to write-side validation of new labels.

## Decisions

- `adopt` relies on `checked` (hence `_item_rules`) instead of its own `label_reads_back` loop.
- The collision check reads a label the way `parse_body` reads a plain field: the text before
  the first colon, cut at a parenthesis or ` of `; if that is a grammar label and differs from
  the label, the entry is refused.

## Risks / Trade-offs

- None material; labels that read back through the plain-field grammar keep working.
