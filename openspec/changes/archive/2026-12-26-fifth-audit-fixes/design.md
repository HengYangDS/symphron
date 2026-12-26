## Context

Five read-only audits of 0.10.6 at `611e659` produced 56 findings with concrete cases. This
Change fixes all of them. Each fix starts with a test that fails first.

## Goals / Non-Goals

**Goals:** every Must fix, Should fix and Nice to have finding is fixed with a regression test.

**Non-Goals:** no new command, no new record format, no behaviour change for ordinary inputs.

## Decisions

- **Tab width:** after cutting a line, the remainder is re-measured from column zero so tab
  stops and zero-width characters cannot leave a stale width or loop forever.
- **Destination order:** candidates from every record are sorted by their parsed instant before
  the limit is applied.
- **Duplicate user records:** the `seen` map keeps a content signature per key and stops with
  `UnknownFormat` when the same key carries different content.
- **Hermes deadline reads:** copies are limited to rows read in this call, and ancestor rows
  are role-checked like new rows.
- **Drifted uninstall:** the backup's event keys decide which keys pre-existed, so an empty
  original key is kept.
- **Field NUL and state validation:** every row validator refuses what the agreement and body
  readers refuse, at the single owner.
- **Extraction guards:** role, relayed sender and form-answer keys are checked at the parse
  boundary, so a wrong shape stops with `UnknownFormat` instead of becoming a word.

## Risks / Trade-offs

- A stricter parser might stop on a record shape that previously passed; each guard is limited
  to the shape the specification names as invalid.
- Hermes YAML reading stays a bounded line scanner, now tolerant of quoting instead of a full
  parser.
