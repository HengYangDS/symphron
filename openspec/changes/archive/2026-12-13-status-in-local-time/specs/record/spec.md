## MODIFIED Requirements

### Requirement: A record's state is reported

`symphron record status` SHALL report, for each record, the body's path, the hash of its text at the
declaration and the hash it holds now, the count of items by state, the time and outcome of the last
update, the time and size of the last delivery, and the agents whose carriers hold its projection.
It SHALL state the two times in the host's local time with its UTC offset, while the status files
and the delivery log keep them in UTC.

#### Scenario: A record nothing has served yet

- **WHEN** `record status` runs on a record that has never been delivered
- **THEN** it reports the body's hashes, the item counts, that no delivery was made, and the agents
  reached

#### Scenario: A body changed outside the product

- **WHEN** the body's text no longer hashes to the hash the declaration recorded
- **THEN** the report shows both hashes, so the change is visible without the product having made it

#### Scenario: A record past its end date

- **WHEN** a record's end date has passed
- **THEN** it is reported expired, with the one command that extends it

#### Scenario: The report's times

- **WHEN** a record's ledgers were updated and its projection was delivered
- **THEN** the report states the update's time and the delivery's time as the local date, time and
  UTC offset, and the files keep them in UTC

#### Scenario: A stored time the hook did not stamp

- **WHEN** a status file or the delivery log holds a time that is not in the hook's stamp form
- **THEN** the report shows it as stored
