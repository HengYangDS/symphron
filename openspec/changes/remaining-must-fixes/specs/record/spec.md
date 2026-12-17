## ADDED Requirements

### Requirement: Record identity follows the disk's letter case

Record names and ledgers folders SHALL be unique under case folding, so that two records differing
only in letter case are refused. A scope, body or ledgers path that exists SHALL be compared with
its symbolic links resolved and spelled as the disk holds it.

#### Scenario: Two records whose names differ only in case

- **WHEN** a configuration declares a record `NOTES` and a record `notes`, or `record init` is
  given a name another record holds in other letter case
- **THEN** the configuration is a fault naming the second record, or the command refuses and
  writes nothing

#### Scenario: Two records whose ledgers folders differ only in case

- **WHEN** two records name ledgers folders whose paths differ only in letter case
- **THEN** the configuration is a fault naming both records

#### Scenario: A scope typed in another letter case

- **WHEN** the disk ignores letter case, the scope directory exists as `Projects`, and the
  declaration or `record init` spells it `projects`
- **THEN** the record holds the scope spelled as the disk holds it, and serves a session whose
  working directory is that directory
