## ADDED Requirements

### Requirement: The check lists the chats that no record serves

`symphron install --check` SHALL list each private Hermes chat without a directory that holds typed
messages and that no record in force names, as `<source>:<chat id>` with the count of its messages. It
SHALL read the store only.

#### Scenario: A chat that no record names

- **WHEN** the store holds such a chat
- **THEN** the check names it, its count and the setting that serves it

#### Scenario: A store that cannot be read

- **WHEN** there is no store, or it cannot be read or lacks the columns
- **THEN** the check says nothing of chats when there is no store, and otherwise names the failure
