## Context

The hook stamps every time it keeps with `_now()`, `%Y-%m-%dT%H:%M:%SZ` in UTC: the status beside
the ledgers (`updated_at`, `failed_at`, `started_at`) and each delivery-log entry. `_status_line`
prints the status's stamp as stored, and the projection carries no other time. An agent therefore
has one time in front of it, in UTC, and it is not the time of the message it is answering.

## Goals / Non-Goals

**Goals:**

- The agent reads the time of the turn's message, and the time of the last ledger update, as the
  person's clock on this host shows them, with the offset that lets it compute UTC when it needs to.

**Non-Goals:**

- Changing what is stored: the ledgers, the status files and the delivery log stay in UTC, so that
  their readers and their order do not depend on where they were written.
- `symphron record status`, which prints the last update's stamp to the person. The same helper
  would serve it; it is left for its own Change, so that this one stays the projection.

## Decisions

### 1. The host's own zone, with no setting

The local time is the one the system clock of the host running the hook gives
(`datetime.astimezone()` with no argument). The person reads that clock on the same host. A setting
naming a zone would be a second source for what the system already holds, and would be wrong as
soon as the host moved.

### 2. ISO 8601 with the offset, no zone name

`2026-12-14 05:12:03+08:00`: date, time and offset, with a space for the `T`. The offset lets an
agent compute UTC without guessing; zone abbreviations are ambiguous and are not used.

### 3. The hook's clock at the prompt is the message's time

The hook reads no time from the payloads of the three clients. It runs when the client hands it the
prompt (Claude Code and Codex `UserPromptSubmit`) or when the turn starts (Hermes `pre_llm_call`,
which Hermes runs once per user turn), so its own clock at that moment is the time the turn's
message arrived, within the seconds the client takes to start the hook. At a session start the line
says only when the projection was made.

### 4. One line, made where the context is made

`_context` builds the context for all three hooks, the failure context included, so the line is
added there once. It comes right after the line a resumed, compacted or forked session carries,
which stays first, and before the ledger status. The projection's own budget is not charged: the
status line already sits outside it.

### 5. What was surveyed

`tool-survey` on 2026-12-14 for "format a UTC timestamp in the host's local time with its offset in
a Python hook" listed no Skill or tool for it; the standard library's `datetime` does it in two calls.

## Risks / Trade-offs

- **A wrong system zone shows a wrong local time.** The offset is printed, so the UTC time stays
  computable; the host's clock is wrong in the same way for everything else on it.
- **The arrival time is the hook's.** It may trail the person's submission by the seconds the client
  takes to start the hook; the line names it as the arrival, which is what the agent needs.
- **About seventy more characters per projection.** Outside the projection's budget, like the status
  line.
