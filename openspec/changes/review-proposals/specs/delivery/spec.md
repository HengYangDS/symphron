## ADDED Requirements

### Requirement: The person reviews the judge's proposals in the terminal

`symphron proposals review` SHALL show each unreviewed card, one at a time, and read one answer
line for it. It SHALL append each verdict to `reviews.jsonl` beside the ledgers before showing
the next card, with the level and reading kept, the level and reading proposed and the seconds the
card was shown. A message with a stored verdict SHALL not be shown again.

#### Scenario: A card accepted as proposed

- **WHEN** the person answers a card with an empty line
- **THEN** a review entry with the verdict `accepted` and the proposed level and reading is stored

#### Scenario: A card accepted with another level or reading

- **WHEN** the person answers with a level's number, or with `e` and then a new reading
- **THEN** the review entry is `accepted` with that level or that reading, and records that the
  level or the reading was changed

#### Scenario: A card rejected

- **WHEN** the person answers `r`
- **THEN** the review entry is `rejected`

#### Scenario: A card skipped and the review stopped

- **WHEN** the person answers `s` for one card and `q` for the next
- **THEN** no entry is stored for either, the command ends, and both are shown at the next review

#### Scenario: A reviewed message

- **WHEN** a review entry is stored for a message
- **THEN** later reviews do not show its card

### Requirement: A review judges again what the hook could not answer in time

Before showing cards, a review SHALL judge again each message whose latest answer is an
abstention whose reason starts with one of the conventions' retry reasons, with the review's time
limit, and SHALL append the answer to `proposals.jsonl` as a `rejudge` entry, leaving the earlier
entries as they were.

#### Scenario: An abstention for the deadline

- **WHEN** a message's latest answer is an abstention because the deadline was reached
- **THEN** the review runs the judge for it once, stores a `rejudge` entry, and shows its card when
  the new answer proposes a level

#### Scenario: An abstention for another reason

- **WHEN** a message's latest answer is an abstention for a reason not on the list
- **THEN** it is not judged again

### Requirement: The review measures are printed

`symphron proposals --stats` SHALL print, from the reviews ledger, the accepted and rejected
cards, the share of accepted cards whose level and whose reading the person changed, the median and
mean seconds per card, and the cards and abstentions still waiting.

#### Scenario: Reviews stored

- **WHEN** reviews are stored for a record
- **THEN** the measures are printed for it

### Requirement: Accepted cards not yet in the body are listed and counted for the agent

`symphron proposals --accepted` SHALL list the accepted cards whose message no item of the body
quotes, with the level and reading to write. When there are any, the projection delivered to the
agent SHALL carry one line with their number and that command.

#### Scenario: An accepted card not yet written

- **WHEN** a card is accepted and no item's words quote its message
- **THEN** `--accepted` lists it and the projection names one card waiting

#### Scenario: An accepted card written by the agent

- **WHEN** an item of the body quotes the accepted message
- **THEN** `--accepted` does not list it and the projection has no waiting line
