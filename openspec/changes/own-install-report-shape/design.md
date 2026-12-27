## Context

Four producers build report dicts with different keys; one renderer module consumes them by
`.get` and emits the dict as JSON keys. Tests read the raw dicts.

## Goals / Non-Goals

**Goals:** one declared shape per operation, one renderer reading it by attribute, JSON
output unchanged; tests assert values, not key lists.

**Non-Goals:** no change to the install/check/uninstall behaviour or text; no change to the
records module's report dict, which is wrapped, not redefined.

## Decisions

- **Shapes in `report.py`:** frozen dataclasses for the four reports and their records,
  with optional fields defaulting to `None`. `to_dict()` writes only keys today's producer
  wrote, in the same order (`apply` keeps `"run": None`; `chats_fault`, `record_fix`,
  `block_file`, `trust`, `trust_fix`, `hook_host`, `reply_form_check` appear only when set).
- **RecordReport:** a typed view carrying the fields the renderer reads (`name`, `fault`,
  `total`, `expiry`, `current`, `chats`) plus the original dict, which `to_dict()` returns
  unchanged; the records module owns that dict.
- **Producers:** `check`, `plan`, `apply` and `uninstall` construct the dataclasses;
  `inspect.agent_entry` returns a `CheckAgent`; `install/__init__.py` exports the report
  values too only if tests or callers need them.
- **Tests:** existing install tests read attributes; new tests build report values by hand
  (with optionals absent and present), render them, and assert `Result.fields`, `Result.state`
  and `Result.keys` come from the declared fields.

## Risks / Trade-offs

- Many install tests read the old dict keys; each is updated in this change.
- `check`'s record dict is large and owned by `record/registry.py`; wrapping it keeps JSON
  exact while giving the renderer attribute access.
