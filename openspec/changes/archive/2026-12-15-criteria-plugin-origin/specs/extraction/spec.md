## ADDED Requirements

### Requirement: A plugin's message is not recorded as the person's own words

The Claude Code criteria SHALL give the origin kind the client writes for a plugin's command the
class `other`, so that the record's text is kept verbatim with its provenance and left out of the
person's words. An origin kind the criteria do not name SHALL still stop the run.

#### Scenario: A plugin's command in a session record

- **WHEN** a user-role record states `origin.kind` = `plugin`
- **THEN** the record is left out of the messages, counted under `origin.kind=plugin`, and the run
  continues

#### Scenario: An origin kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** the run stops with `UnknownFormat` naming the kind
