# Design

## Context

`_update` runs one update against a deadline: the hook's declared timeout less its allowance. Each
agent's work reads its session record against a shorter deadline and then stores what it read
against the update's own. The reads for Hermes and Codex compute `time.monotonic() + max(left, 0) /
2`; the read for Claude Code computes `time.monotonic() + left / 2` after it has returned on a
`left` that is not positive.

## Goals / Non-Goals

**Goals:**

- A test per agent that fails when the read's deadline is not half the time left.
- The share written once.

**Non-Goals:**

- Changing the share, the limit or what an update does when it reaches it.

## Decisions

- **Measure the deadlines the hook passes, not elapsed time.** A test that waits for a slow read
  would take seconds and depend on the host's load. The helper wraps the read and `store_words` and
  records the read's deadline, the time it was called and the update's deadline that `store_words`
  receives; the share is the read's time over the update's time left at that moment. Only
  `unittest.mock.patch.object` from the standard library is needed; `tool-survey` listed no tool
  that covers a test of this kind.
- **Start the read with less than the limit left.** In a fresh update the time left is the whole
  limit, so half the time left equals half the limit and a test cannot tell them apart. The helper
  sets the limit to 10 s and moves the hook's clock 6 s on once the update's deadline is set, so the
  read starts with 4 s left: a read given half the limit, or ending half the limit before the
  update's end, then fails the test, as does a read given all or a third of the time left.
- **Pin the share to one half, within a small tolerance.** A test of "at most half" would pass a
  read given no time at all, which stores nothing either.
- **One helper, `_read_deadline(deadline)`, beside `_update_limit`.** It clamps the time left at
  zero, which the Claude Code read does not need after its early return and which costs nothing
  there.

## Risks / Trade-offs

- The helper patches module attributes of `symphron.delivery.hook` → a rename of `store_words` or
  of a reader there breaks the helper loudly, not silently.
