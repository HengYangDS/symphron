## MODIFIED Requirements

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
