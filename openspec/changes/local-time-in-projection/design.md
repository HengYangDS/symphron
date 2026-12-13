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
prompt (Claude Code and Codex `UserPromptSubmit`) or when the turn starts (Hermes `pre_llm_call`),
so its own clock at that moment is the time the turn's message arrived, within the seconds the
client takes to start the hook. That Hermes runs `pre_llm_call` once per user turn, not once per
model call, rests on Hermes Agent's own source as installed on 2026-12-14: its observability relay
maps the hook to the start of a user turn (`hermes_cli/observability/relay_shared_metrics.py`), and
its conversation loop calls the hook's context per-turn (`agent/conversation_loop.py`); its public
documentation was not read. At a session start, which only Claude Code and Codex project at, the
line says only when the projection was made.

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
- **About a hundred more characters per projection.** The prompt form is 96 characters with its
  newline, the session-start form 79. They are outside the projection's budget, like the status
  line, and the delivery log's `chars` counts them.

## Independent review of this Change (12-14)

A reviewer that had not seen the Change read commit 206da3a against this design and ran the suite on
its own clone. Each finding and its answer:

1. **A status stamp the local clock cannot show made the whole projection fail.** `astimezone()`
   raises `OverflowError` for `0001-01-01T00:00:00Z` in a zone west of UTC, and `_status_line` runs
   inside the projection's `try`. Answered in code: `_local` also catches `OverflowError` and
   `OSError` and shows the value as stored; a test holds that stamp in `America/New_York` and finds
   the projection whole. The test failed on 206da3a.
2. **The failure path had no test.** Answered: a test removes the body and finds the time line
   first on a prompt, and second after the replacement line on a compacted start, each followed by
   the failure text.
3. **Line order was tested only for one Claude Code start.** Answered: the prompt test also finds the
   status line second, and a Codex `resume` start keeps the replacement line first and the time line
   second.
4. **Only a fixed-offset zone was tested.** Answered: a test in `America/New_York` stamps the update
   in January and the prompt in July and finds `-05:00` and `-04:00`, each from its own date.
5. **The zone helper depended on the host.** Answered: `local_zone` skips the test, with the reason,
   when the system cannot set the process's zone or its clock does not take the named zone.
6. **"About seventy more characters" was wrong.** Answered: measured as 96 and 79, stated under
   Risks.
7. **Hermes's once-per-turn claim had no source, and the session-start scenario did not exclude
   Hermes.** Answered: Decision 3 names the Hermes source it rests on and that its documentation was
   not read; the spec's session-start scenario names Claude Code and Codex.
8. **`PROMPTS` listed the same string twice.** Answered: `CLAUDE_PROJECTS` names the Claude Code
   prompt event, used by `PROMPTS` and by the Claude Code handler.
9. **A sub-minute offset for very old stamps.** Reachable only with the stamps of finding 1; no
   change.
10. **The changelog did not say `record status` still prints UTC.** Answered: it does now.
