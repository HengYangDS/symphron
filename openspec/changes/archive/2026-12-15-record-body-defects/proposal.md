## Why

`record status` counts a body's items but says nothing about whether the items in force can be
acted on: a goal or task with no Carrier and no Plan, a constraint with no Held by, a question with
no Answered by, or a Plan that names a file the item never appears in, all read as normal. The
owner-intent skill's hook checks these fields today in a second reader of the same body grammar
(`record_defects` in the notes repository's `turn-checks.py`), and its own comment says the check
belongs in `record status`. One grammar, one answer.

## What Changes

- `src/symphron/conventions.toml` declares, in `[body]`, the fields each level requires and which
  required field is a file.
- `src/symphron/record/view.py` gains `body_defects`, a check over the items `parse_body` already
  returns.
- `record status` states the defects: the count, one line per item, or `none`. A body it cannot read
  keeps its existing fault report and states no defects.
- Nothing else changes. Turn delivery and the projection are untouched: a defect is visible in the
  report, not a refusal.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the status report states each item in force that lacks a field its level requires, or
  whose Plan does not name it.

## Impact

`src/symphron/conventions.toml`, `src/symphron/record/view.py`, `src/symphron/record/registry.py`,
`src/symphron/cli.py` and `tests/test_record_status.py`. After the product reports these defects, the
notes repository's `turn-checks.py` deletes its own copy of the check; that is a change in another
repository and is not part of this one.
