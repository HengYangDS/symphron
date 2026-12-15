## MODIFIED Requirements

### Requirement: Words are redacted before they are stored

The words store SHALL replace every secret a scanner finds in a text with a mark naming the rule before it writes the text, and SHALL write nothing when the scan cannot run. It SHALL send the texts of one store to the scanner in batches of a declared size, so that the number of scanner runs grows with the batches and not with the texts, and each text SHALL be replaced with the secrets its batch reports.

#### Scenario: A text with a secret

- **WHEN** a message's text holds a token the scanner recognises
- **THEN** the stored text has the token replaced by a mark naming the scanner's rule, the rest of the text unchanged, the hash of the redacted text, and the number of redacted places

#### Scenario: A text without a secret

- **WHEN** the scanner finds nothing in a message's text
- **THEN** the text is stored unchanged with zero redacted places

#### Scenario: The scanner cannot run

- **WHEN** the scanner is missing or exits with an error
- **THEN** the store stops with an error and writes no line

#### Scenario: A batch of texts

- **WHEN** several texts are stored at once
- **THEN** the scanner runs once per batch of the declared size, and each text keeps its own replacement and its own count

#### Scenario: A batch the deadline stops

- **WHEN** the deadline passes between two batches
- **THEN** the texts of the finished batches are returned and the batches after it are not scanned
