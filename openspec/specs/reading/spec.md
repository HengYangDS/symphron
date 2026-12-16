# reading Specification

## Purpose

One bounded read for every JSON text the product reads: one declared depth limit, enforced
before the interpreter's parser runs, so that a record nested too deep is refused the same way
on every supported interpreter.

## Requirements

### Requirement: Every JSON read is bounded at one depth limit

One limit, declared once, SHALL bound the nesting of every JSON text the product reads. Text nested
deeper SHALL be refused before the parser runs, so that the same text is refused on every supported
interpreter.

#### Scenario: Deeper than the limit, on any supported interpreter

- **WHEN** a hook payload, session record, ledger head or line, trust file, scanner report,
  installation manifest, session status, cursor or place, adoption note, delivery log line or
  judge sidecar answer is nested deeper than the limit
- **THEN** the read refuses it before the parser runs

#### Scenario: Within the limit, read unchanged

- **WHEN** the same text is nested within the limit
- **THEN** the value is the one the interpreter's parser returns for it

#### Scenario: A status nested too deep when the records are reported

- **WHEN** `record status` reads a session status nested deeper than the limit
- **THEN** it reports that record without that status's outcome and exits successfully

### Requirement: A refusal reads as text that cannot be parsed

A refused text SHALL reach its caller as text that cannot be parsed, the state the delivery and
extraction specs name for a record nested too deep to parse and the record and install specs name
for text that cannot be parsed.

#### Scenario: The caller's handling is the one its spec states

- **WHEN** a record of any of those kinds is refused for depth
- **THEN** the caller takes the same path its spec states for a record nested too deep to parse

### Requirement: Brackets that are text do not count

Bracket characters inside a JSON string, escaped or not, SHALL NOT count toward the limit.

#### Scenario: A deep-looking string value

- **WHEN** a string value holds thousands of square or curly brackets
- **THEN** it does not count toward the limit, and the value is read
