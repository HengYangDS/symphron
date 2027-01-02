## MODIFIED Requirements

### Requirement: The Hermes hook serves a named private chat

For a session to which the store states no directory, the Hermes hook SHALL serve the record in
force that names its chat, when the chat is a private one on a channel the criteria list: the
store states `dm` and the person's id as the chat's. The projection SHALL select items by
applicability, directory and prompt as any projection does: those that apply everywhere, those
whose pattern meets a path the message names, and every item in force when the message states
no path.

#### Scenario: A named private chat

- **WHEN** a turn begins and ends in a private chat that a record names
- **THEN** the projection is put in front of the model, and what the person typed is stored

#### Scenario: A new session of the chat

- **WHEN** the chat goes on under another session id
- **THEN** it is served as before

#### Scenario: Items of a project

- **WHEN** the record holds items that apply to a project alone and the message names no path
- **THEN** the projection shows them, as it shows every item in force

#### Scenario: A path named in the message

- **WHEN** the record holds an item that applies to a project and the message names a path inside
  its pattern
- **THEN** the projection shows the item

#### Scenario: Another chat or a group

- **WHEN** the session belongs to a chat that no record names, or to a group that a record names
- **THEN** it is not served, and nothing of it is stored

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration holds a fault and a turn begins in any Hermes conversation
- **THEN** the line there says that no record is projected, and names neither the fault, the file, a chat nor
  a command
