## ADDED Requirements

### Requirement: The check names the records folder and, for Hermes, the process that reads it

`--check` SHALL report the records folder it resolved from `SYMPHRON_HOME` or the home default, and
SHALL print that folder. For Hermes it SHALL report that its hooks run in the Hermes gateway
process, whose own environment selects the records folder. The check SHALL name only the folder it
read and SHALL NOT claim the gateway reads the same one; it changes nothing.

#### Scenario: The records folder is named

- **WHEN** the check runs with `SYMPHRON_HOME` set to a folder
- **THEN** the report names that folder, and the printed report shows it

#### Scenario: Hermes's entries are reported with their host

- **WHEN** the check reports the Hermes agent, whether its entries are present or absent
- **THEN** the report says that the agent's hooks run in the Hermes gateway process, whose
  environment selects the records folder, and the printed report says the same
