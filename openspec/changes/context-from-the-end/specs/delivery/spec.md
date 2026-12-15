## ADDED Requirements

### Requirement: The judge's context is found from the end of the session record

The hook SHALL find the previous agent turn of the judged message by reading the Claude Code
session record from its end, so the bytes it reads grow with the distance between the end of the
record and that turn, not with the size of the record. The turn found SHALL be the last assistant
record before the message that showed the person text or a control question.

#### Scenario: A long session record

- **WHEN** the judged message and the agent turn before it are the last records of a session
  record many times larger than one read block
- **THEN** the context is that agent turn's text, and at most two blocks of the record are read

#### Scenario: A turn longer than a block

- **WHEN** the agent turn before the message is one line longer than a read block
- **THEN** the whole turn is the context, cut to the context limit

#### Scenario: Records between the turn and the message

- **WHEN** other messages, side-chain records or tool calls that show nothing lie between the
  agent turn and the message
- **THEN** they are passed over and the agent turn is the context

#### Scenario: The message is not in the record

- **WHEN** the session record does not hold the judged message
- **THEN** there is no context
