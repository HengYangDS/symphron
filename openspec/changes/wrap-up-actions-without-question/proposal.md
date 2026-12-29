## Why

A Claude Code `mcp__ccd_turn__wrap_up` call may carry `actions` without `ask`; the app draws no
box then. The extractor refused that call with `UnknownFormat` ("called with actions but no
question"), so the 2026-12-29 words audit could not read four conversations that contain such a
call. A call that shows no question must not stop the read, and its actions were never offered.

## What Changes

- `symphron.extraction.claude_code`: a buttons control called without a question records no
  question and opens no offer; its actions are not treated as offered labels. A question that is
  present but not text still stops the read.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`src/symphron/extraction/claude_code.py` and its tests only.
