## ADDED Requirements

### Requirement: A projection states its times in the host's local time

Each delivery hook SHALL put in the projection's context the time it was made, in the host's local
time with its UTC offset, saying on a prompt that the turn's message arrived then, and SHALL state
the time of the last ledger update in the same form, while the ledgers, the status and the delivery
log keep their times in UTC.

#### Scenario: A prompt

- **WHEN** a prompt of a served session brings a projection (Claude Code or Codex
  `UserPromptSubmit`, Hermes `pre_llm_call`)
- **THEN** the context says that the turn's message arrived at the hook's time, written as the local
  date, time and UTC offset

#### Scenario: A resumed or compacted session

- **WHEN** Claude Code or Codex receives a projection at a session start
- **THEN** the line saying earlier projections are replaced stays first, and the next line says when
  the projection was made, in the same form

#### Scenario: The ledger update

- **WHEN** the ledgers of the session were updated, or an update failed or has not finished
- **THEN** the status line states that time in the host's local time with its offset, and the status
  file keeps it in UTC

#### Scenario: A status time the hook did not stamp

- **WHEN** the status holds a time that is not in the hook's stamp form, or one the local clock
  cannot show
- **THEN** the status line shows it as stored, and the projection is still made
