## ADDED Requirements

### Requirement: A turn that did not end well is stored too

The hooks SHALL update the ledgers at the end of a turn whichever way it ended, on every event by which the
client states one: for Claude Code `Stop`, `StopFailure` and `Interrupt`, for Codex `Stop` and `Interrupt`,
for Hermes `post_llm_call` and `on_session_end`. A second event of one turn SHALL store nothing twice.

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
- **THEN** each message of the turn is stored once

#### Scenario: The mark of an interruption

- **WHEN** the client writes into the session's record that a turn was interrupted, as a message of the user's
  role
- **THEN** the mark is left out and the messages around it are stored

#### Scenario: A message right after an interruption

- **WHEN** a prompt arrives while the update of the interrupted turn is within its time limit
- **THEN** the prompt says nothing of it, and a later prompt says that it did not finish if it did not
