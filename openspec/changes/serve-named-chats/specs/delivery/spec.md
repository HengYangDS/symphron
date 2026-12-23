## ADDED Requirements

### Requirement: The Hermes hook serves a named private chat

For a session to which the store states no directory, the Hermes hook SHALL serve the record in force that
names its chat, when the store states that the chat is a private one. The projection SHALL hold the items
that apply everywhere and those that a path in the message meets.

#### Scenario: A named private chat

- **WHEN** a turn begins and ends in a private chat that a record names
- **THEN** the projection is put in front of the model, and what the person typed is stored

#### Scenario: A new session of the chat

- **WHEN** the chat goes on under another session id
- **THEN** it is served as before

#### Scenario: Items of a project

- **WHEN** the record holds items that apply to a project alone, and the message is empty or names no path
- **THEN** the projection counts them and shows none of them

#### Scenario: Another chat or a group

- **WHEN** the session belongs to a chat that no record names, or to a group that a record names
- **THEN** it is not served, and nothing of it is stored
