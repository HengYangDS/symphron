## ADDED Requirements

### Requirement: The check lists the chats that no record serves

`symphron install --check` SHALL list each private Hermes chat without a directory that holds typed
messages and that no record in force names, as `<source>:<chat id>` with the count of its messages. It
SHALL read the store only.

#### Scenario: A chat that no record names

- **WHEN** the store holds such a chat
- **THEN** the check names it, its count and the setting that serves it

#### Scenario: A chat without its person's id

- **WHEN** the store states for such a chat another user id than the chat's, or none, as for a chat that Hermes
  opened itself
- **THEN** the check names it and says that no record can serve it, whether one names it or not

#### Scenario: A store that cannot be read

- **WHEN** the store is there and is locked or damaged
- **THEN** the check names the failure; without a store or its columns it says nothing of chats
