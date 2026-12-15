## Why

The judge shares the end-of-turn hook's time with the ledger update. Building its input reads the
previous agent turn from the session record, and that read went through the record from its first
line to the message. A Claude Code session record grows for as long as the session lives; on a
long session of several hundred megabytes the read alone took more than two seconds, and the turn
it served had its answer cut by the deadline after the model had already produced it. The message
the judge asks about is the one the turn has just stored, so it sits at the end of the record.

## What Changes

- The previous agent turn is found by reading the session record from its end, a block at a time,
  back to the message and then to the agent turn before it. The bytes read grow with the distance
  from the end, not with the size of the record.
- What is found is unchanged: the last assistant record before the message that showed the person
  text or a control question, joined and cut to the context limit; hidden records are passed over;
  a message absent from the record has no previous turn.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the judge's context is found from the end of the session record.

## Impact

- `src/symphron/extraction/context.py`, a new `tests/test_judge_context.py` and `CHANGELOG.md`.
- No interface, configuration or ledger changes; no new dependency.
