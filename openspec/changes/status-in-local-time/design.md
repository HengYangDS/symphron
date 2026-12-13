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

### 3. `install --check` shows the same form

Its JSON records are the same report, so their `update` and `delivery` fields now carry the local form. The form is ISO 8601 with an offset, so the instant stays exact for a program that reads it. No test or caller reads those two fields' old form.

### 4. A stored time the hook did not stamp is shown as stored

`local_time` keeps the projection's rule: a value that is not in the stamp form, or that the local clock cannot show, is returned as it is, so the report still says what the file holds.

## Risks / Trade-offs

- A JSON reader that parsed the trailing `Z` must now accept an offset. None exists in the repository; the form is still standard.
- Two status lines written at different offsets (the host's zone changed between them) are still ordered by their UTC stamps, and each shows the offset it is rendered with now.
