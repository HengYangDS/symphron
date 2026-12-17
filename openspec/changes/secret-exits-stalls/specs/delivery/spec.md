## MODIFIED Requirements

### Requirement: The Claude Code hook proposes a reading when a judge is configured

When the configuration names a judge sidecar and a Claude Code turn ends, the hook SHALL, after
the ledgers are updated, judge the latest stored message the person sent in the served session,
sending it as the words ledger stored it with any context redacted the same way. The answer SHALL
go to a proposals ledger beside the ledgers, holding the message's redacted question and redacted
hash, never to the words, question or reading ledgers or the body. Without a judge nothing is
written.

#### Scenario: A turn ends without a stored person message

- **WHEN** `Stop` runs and the update stored no message whose source is the person's own or a
  control reply
- **THEN** the sidecar is not run and no proposal entry is written

#### Scenario: A judged message holds a secret

- **WHEN** the person's stored message, or the question a control reply answers, holds a token the
  scanner recognises
- **THEN** the sidecar receives the text and question with the token replaced by a mark, the
  proposal entry holds the mark and the hash of the redacted text, and no line of the proposals
  ledger holds the token

#### Scenario: A judged turn holds a secret

- **WHEN** the previous agent turn sent as the judge's context holds a token the scanner
  recognises
- **THEN** the sidecar receives that turn with the token replaced by a mark, or receives no
  context when the deadline leaves no time to scan it

#### Scenario: Two answers of one form whose questions redact alike

- **WHEN** both answers of a form have questions that become the same text once redacted and each
  is judged
- **THEN** each has its own proposal entry, carrying its own position among the form's answers
