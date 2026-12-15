## ADDED Requirements

### Requirement: An item in force states the fields its level requires

`symphron record status` SHALL list every item whose state is projected and that lacks a field its
level requires, and the fields each level requires SHALL be declared in the record's body
conventions. A field whose value begins with `none` SHALL count as present. An empty value SHALL count as
missing. An item whose state is not projected SHALL NOT be checked. When no defect is found the report SHALL say so in a line of its
own.

#### Scenario: An item in force that lacks a required field

- **WHEN** an active task states no Carrier and no Plan, and an active constraint states no Held by
- **THEN** the report states the count and lists `T-1 (task) lacks Carrier`, `T-1 (task) lacks Plan`
  and `C-1 (constraint) lacks Held by`

#### Scenario: A required field written as none

- **WHEN** a required field's value begins with `none`
- **THEN** the field counts as present, its reason included

#### Scenario: An item whose state is not projected

- **WHEN** a task is done and lacks its required fields
- **THEN** it is not checked and no defect is reported for it

#### Scenario: A body with no defects

- **WHEN** every item in force states its required fields and each Plan names its item
- **THEN** the report states `body defects: none`

### Requirement: A Plan names the item it serves

When a projected item's Plan's first word ends in `.md`, `record status` SHALL read that path
relative to the repository root above the body — the first ancestor holding `.git`, else the body's
own folder — and SHALL list the item when the file cannot be read or does not state the item's
identifier as a whole token. A Plan whose first word does not end in `.md` names no file and SHALL
be listed.

#### Scenario: A Plan that does not name the item

- **WHEN** an active task's Plan reads `notes/plan.md` and that file does not name `T-1`
- **THEN** the report lists `T-1 (task) Plan notes/plan.md does not name it`

#### Scenario: A Plan naming another identifier

- **WHEN** the file states `T-10` and not `T-1`
- **THEN** the Plan does not name `T-1` and the defect is listed

#### Scenario: A Plan that names the item

- **WHEN** the file a Plan names states `T-1` as a whole identifier
- **THEN** the Plan is not a defect
