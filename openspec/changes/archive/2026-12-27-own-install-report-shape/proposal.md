## Why

`plan`, `apply`, `uninstall` and `check` return loose dictionaries, and `install/report.py`
reads them through `.get` defaults while taking `--json` keys straight from the raw dict.
What is displayed and what is emitted as JSON come from two places, so a renamed key can
change the frame silently. The producers and the tests also restate the same key names over
and over.

## What Changes

- `install/report.py` declares the four report values (`PlanReport`, `ApplyReport`,
  `UninstallReport`, `CheckReport`) and their fixed-field records (`PlanAgent`, `ApplyAgent`,
  `FileReport`, `CheckAgent`, `ReplyFormVerdict`, `SkillVerdict`, `RecordReport` as a typed
  view over the record report dict, `ChatReport`, `RunReport`); each report has `to_dict()`
  that keeps today's JSON keys, key order and omission of unset optionals.
- The four renderers read attributes, no longer `.get`, and build `Result.keys` from
  `report.to_dict()`; `keys` and displayed fields come from the same declared fields.
- `plan`, `apply`, `uninstall` and `check` return these values; `inspect.agent_entry` builds
  a `CheckAgent`; callers and tests read attributes instead of string keys.
- Observable output and JSON structure do not change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/install/report.py`, `check.py`, `install.py`, `inspect.py`, and the install
tests.
