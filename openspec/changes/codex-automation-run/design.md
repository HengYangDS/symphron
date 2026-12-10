## Context

Codex states a content kind for every item it hands the model. Context that a client attaches to a
turn is stated as `additional_content.<key>`, one kind per key the client sends (Codex 0.175.0, test
`context_annotations.rs`, where an application key arrives with the developer's role). Codex's app
server registers `automation_run` as the untrusted source that supplies the prompt when a turn starts
from context alone (`extensions.rs`, `registry.rs` on Codex's main branch). What follows was observed,
not read in the source: a local log written on 2026-12-06 holds two messages that state only
`additional_content.automation_run`, each with the user's role and each wrapping the saved task of
an automation, and each in a turn declared with the trigger `automation_heartbeat_scheduled`.

## Goals / Non-Goals

**Goals:**

- A session that has had a scheduled run is read, with the scheduler's prompt left out and counted.

**Non-Goals:**

- Reading every `additional_content.*` kind as injected. The criteria name each kind they have seen,
  so a key a client adds later stops the run until someone checks what it carries.
- Checking another Codex release against the whole format; `checked_versions` is unchanged.

## Decisions

- **List the one kind, not the namespace.** Every `additional_content.*` kind comes from a client,
  so a prefix rule would also be true today. It would, however, let a future key that carries the
  person's own words pass silently as injected; an explicit list stops on it instead. The cost is
  one entry per new key, which the stop makes visible.
- **Left out as injected, not returned as another class.** The prompt repeats a task saved when the
  automation was set up; it is not what the person said in that turn. The extraction's contract
  already leaves a scheduled prompt out where a record states one, as Claude Code's records do
  (requirement "Messages are sorted by evidence of origin", scenario "A generated record").

## Risks / Trade-offs

- [The saved task was written by the person when the automation was set up] → Its words are not
  extracted from the runs. The extraction reads what a person said in a turn; the setup turn, when
  it happened in a session, is read there.
