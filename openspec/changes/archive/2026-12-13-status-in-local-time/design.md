## Context

The hook stamps each time it keeps with `%Y-%m-%dT%H:%M:%SZ`, in UTC: the status beside the ledgers (`updated_at`, `failed_at`, `started_at`) and each delivery-log entry (`at`). Change `local-time-in-projection` added `_local` to `delivery/hook.py`, which shows such a stamp in the host's local time with its offset, and used it in the projection. Its design left `symphron record status` for its own Change. `record/registry.py` builds the status report: `_update_state` picks the latest status by its stored stamp and returns `"<stamp> <state>"`, and `_delivery` returns the last delivery's stamp; `cli.py` prints both, and `install --check` puts the same report in its records.

## Goals / Non-Goals

**Goals:**

- The person reads the status report's two times as their own clock shows them, with the offset that makes each exact.
- One function shows a stored stamp in local time, used by the projection and by the status report.

**Non-Goals:**

- Changing what is stored: the status files and the delivery log stay in UTC, so that their readers and their order do not depend on where they were written.
- A setting for the zone: the host's own zone is the person's, as `local-time-in-projection` decided.

## Decisions

### 1. The stamp form and its local rendering belong to the registry

`STAMP` and the local rendering move from `delivery/hook.py` to `record/registry.py` as `STAMP` and `local_time`. The registry already reads the files that carry these stamps, and the hook already imports from the record package, so the move adds no import direction. Leaving the function in the hook would make the status report import the whole delivery module, with its extraction code, to format a time.

### 2. Convert where the report's text is made, compare on the stored stamp

`_update_state` keeps choosing the latest status by comparing the stored UTC stamps, which order correctly as strings, and converts only the stamp it reports. `_delivery` converts the stamp it returns. `cli.py` prints the report as before.

### 3. `record extend` and `install --check --json` show the same form

`record extend` prints the record it extended with the same lines as `record status`, so its two times change with them. `install --check --json` puts the same report in its records, so their `update` and `delivery` fields now carry the local form; its human form prints neither time. The form is ISO 8601 with an offset, so the instant stays exact for a program that reads it. No test or caller reads those two fields' old form.

### 4. The status tests get their own module

`tests/test_record_in_force.py` stood at 499 of the 500 effective lines ETHOS admits per file, so the new tests would have pushed it over. `ReportingTheRecord` moves, unchanged, to `tests/test_record_status.py` with the new tests, and takes the shared `Case` and `BODY` from the old module, as `test_view.py` takes its fixtures from `test_state.py`. The old module keeps the tests that serve records and the review's defect cases. `tool-survey` found nothing that splits a test module; the move is a cut and an import.

### 5. A stored time the hook did not stamp is shown as stored

`local_time` keeps the projection's rule: a value that is not in the stamp form, or that the local clock cannot show, is returned as it is, so the report still says what the file holds.

## Risks / Trade-offs

- A JSON reader that parsed the trailing `Z` must now accept an offset. None exists in the repository; the form is still standard.
- Two status lines written at different offsets (the host's zone changed between them) are still ordered by their UTC stamps, and each shows the offset it is rendered with now.

## Independent review of this Change (12-14)

A reviewer that had not seen the change read it on a copy, ran the suite (632 tests) and the linter, and found nothing blocking. Its findings and their answers:

- `record extend` prints the same report and was missing from Decision 3: added there and to the proposal.
- The proposal said `install --check` takes its record lines from the report; only its JSON carries the two times: the proposal now says so.
- `_delivery`'s docstring still said the time is as the hook logs it: it now says the time is shown in local form.
- The failed and running states, and the bytes still to be read, were not exercised through `record status`: a test of a failed update with bytes behind now checks that line in the local form.
- The hook imports `STAMP` and `local_time` from `record.registry` rather than through the record package: kept, because the package's surface serves the record's readers and these two serve the files beside the ledgers; Decision 1 gives the reason.
- Other zones, including one with daylight saving time, were not tried by the reviewer: the conversion is the projection's, whose tests already cover a seasonal zone (`tests/local_zone.py`, `SEASONAL`).
