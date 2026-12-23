## ADDED Requirements

### Requirement: A record may name chats

A record MAY declare `chats`, a list of `<source>:<chat id>` as Hermes's store states them. A named chat
SHALL be served besides what the record's scope, sessions and conversations serve, and SHALL not narrow
them. Two records in force SHALL not name one chat.

#### Scenario: A record with a scope and chats

- **WHEN** a record declares a scope and a chat
- **THEN** sessions inside the scope are served as before, and the chat is served too

#### Scenario: A chat that two records name

- **WHEN** two records in force name the same chat
- **THEN** the configuration is refused, naming both records and the chat

#### Scenario: A value of another shape

- **WHEN** `chats` is not a list, or an entry has no source, a source that the criteria do not list or no
  chat id
- **THEN** the configuration is refused, naming the record
