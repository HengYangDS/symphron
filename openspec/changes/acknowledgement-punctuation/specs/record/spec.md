## MODIFIED Requirements

### Requirement: The acknowledgement rule writes destinations at the end of a turn

After a turn's words are stored, the hook SHALL apply the acknowledgement rule to each own typed
message without a destination: when the text with whitespace removed, every character of Unicode
general category `P` dropped and letter case folded is in the conventions' word list within its
length limit, the hook SHALL append a destination of none with reason `acknowledgement`, naming
the rule and its version. Other texts
SHALL stay undestined, and a destined message SHALL not get another entry.

#### Scenario: A listed acknowledgement

- **WHEN** the person typed a text in the acknowledgement list, such as `继续` or `OK`, and it has no destination
- **THEN** the rule writes one entry of none with reason `acknowledgement`, naming the rule and the version the conventions state

#### Scenario: A listed acknowledgement with punctuation

- **WHEN** the person typed a listed word with punctuation, such as `继续推进。`, and it has no destination
- **THEN** the rule writes one entry of none with reason `acknowledgement`, naming the rule and the version the conventions state

#### Scenario: A text outside the list

- **WHEN** the person typed a text whose form with whitespace and punctuation removed and letter case folded is not in the list, or is longer than the limit
- **THEN** the rule writes nothing for it

#### Scenario: A message already destined

- **WHEN** a message in the list already has a destination
- **THEN** the rule writes nothing for it

#### Scenario: The rule version changes

- **WHEN** the conventions change the list or the rule version
- **THEN** later rule entries carry the new version and earlier entries keep the version they were written with
