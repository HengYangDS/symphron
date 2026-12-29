## MODIFIED Requirements

### Requirement: The install plans before it writes

`symphron install` with no operation SHALL report every file, entry and block that an apply would
touch, per agent, and SHALL write nothing.

#### Scenario: A plan over a machine with all three agents

- **WHEN** the command runs with no operation
- **THEN** it prints one line per agent naming the file and each change, and no file's bytes or
  modification time change

#### Scenario: An agent whose configuration is absent

- **WHEN** an agent's configuration file does not exist
- **THEN** the plan reports the agent as absent and would write no hook entry or skill for it, while a reply form it is given is still planned for that agent's block file
