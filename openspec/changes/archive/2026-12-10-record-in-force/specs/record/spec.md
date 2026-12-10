## ADDED Requirements

### Requirement: A record is created by the product

`symphron record init` SHALL write a record's declaration, create its ledgers folder, and print the
record's name, its body's path and its scope, without copying the body and without changing its
bytes.

#### Scenario: A new record over an existing body

- **WHEN** `record init --body PATH --scope DIR` runs over a Markdown body the person already keeps
- **THEN** the declaration names the body by its absolute path and the scope, the ledgers folder
  exists, and the body's bytes and modification time are unchanged

#### Scenario: A body that cannot be used

- **WHEN** the body path is not absolute or cannot be read
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: A scope another record holds

- **WHEN** the scope is inside another record's scope or holds it
- **THEN** the command refuses, naming both records, and writes nothing

### Requirement: A record declares where it is in force

A record SHALL declare one or more absolute directories as its scope, and MAY name session ids that
narrow the served set to those sessions. A record without a scope SHALL serve the sessions it names,
so that a declaration written before scopes existed keeps serving them.

#### Scenario: A record with a scope

- **WHEN** a record declares a scope and no session ids
- **THEN** a session whose working directory lies inside the scope is served, and one outside it is
  not

#### Scenario: A record with a scope and session ids

- **WHEN** a record declares both a scope and session ids
- **THEN** only the sessions it names, and only while their working directory lies inside the scope,
  are served

#### Scenario: A record written before scopes existed

- **WHEN** a record names session ids and no scope
- **THEN** it serves exactly those sessions, as it did before this capability, and no other

### Requirement: A record's state is reported

`symphron record status` SHALL report, for each record, the body's path, the hash of its text at the
declaration and the hash it holds now, the count of items by state, the time and outcome of the last
update, the time and size of the last delivery, and the agents whose carriers hold its projection.

#### Scenario: A record nothing has served yet

- **WHEN** `record status` runs on a record that has never been delivered
- **THEN** it reports the body's hashes, the item counts, that no delivery was made, and the agents
  reached

#### Scenario: A body changed outside the product

- **WHEN** the body's text no longer hashes to the hash the declaration recorded
- **THEN** the report shows both hashes, so the change is visible without the product having made it

#### Scenario: A record past its end date

- **WHEN** a record's end date has passed
- **THEN** it is reported expired, with the one command that extends it
