## ADDED Requirements

### Requirement: A turn that did not end well is stored too

The hooks SHALL update the ledgers at the end of a turn whichever way it ended, on every event by which the
client states one: for Claude Code `Stop`, `StopFailure` and `Interrupt`, for Codex `Stop` and `Interrupt`,
for Hermes `post_llm_call` and `on_session_end`. An event that follows an update of the same turn SHALL
start no other.

#### Scenario: A turn that ends in an API error

- **WHEN** Claude Code runs `StopFailure` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A turn that the person interrupts

- **WHEN** Claude Code or Codex runs `Interrupt` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A Hermes turn without an answer

- **WHEN** Hermes runs `on_session_end` after a turn for which it did not run `post_llm_call`
- **THEN** what the person typed in the turn is stored

#### Scenario: A Hermes turn that was stored already

- **WHEN** Hermes runs `on_session_end` after `post_llm_call` of the same turn stored its words
- **THEN** no second update runs
