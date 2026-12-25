## Context

The preview holds six candidates from the architecture review (`codebase-design` vocabulary) and
one defect from the ponytail audit. Each candidate names the modules that repeat one fact:

- ledger layout: `record/view.py`, `record/state.py`, `record/items.py`,
  `record/destinations.py`, `record/registry.py`, `delivery/context.py`, `delivery/hook.py`;
- delivery: `delivery/hook.py`, `record/config.py`, `delivery/session_state.py`;
- install: `install/install.py`, `install/check.py`;
- extraction: `extraction/questions.py`, `extraction/extract*.py`, `record/record.py`;
- items: `record/view.py`, `record/items.py`, `record/registry.py`;
- expiry: `record/config.py`, `delivery/hook.py`, `record/registry.py`, `install/check.py`,
  `record/destinations.py`.

## Goals / Non-Goals

**Goals:** every fact above has one owner; a caller names one value or calls one interface; the
three agents' update paths share one pipeline; the tests call the same interface as callers.

**Non-Goals:** no change to the public CLI, output, file names or ledger format; no new
dependency; no new capability. The projection's body grammar stays as it is.

## Decisions

- **`Ledgers` is a value rooted at `record["ledgers"]`.** `record["ledgers"]` becomes a `Ledgers`
  (folder + typed members `words`, `questions`, `readings`, `items`, `original`, `destinations`,
  `destination_mark`, `declared`, `deliveries`, and methods `status(session)`, `cursor(file)`,
  `place(agent, file, session)` for session state). `agreement()` and `verify_quotes()` sit on
  the value; the state and view functions take a `Ledgers`. The four `*_path` helpers
  (`destinations.ledger_path`, `destinations.mark_path`, `items.ledger_path`,
  `items.original_path`) and `context._ledgers` are deleted.
- **One pipeline, three sources.** `delivery/sources.py` holds a `Served` value (record, cwd,
  fault, the config's declared records, the outside note for a start, and `no_directory` for a
  Hermes conversation served by a private chat), a `served()` function that makes the one
  serving decision, and one `SessionSource` class per agent whose
  `update(record, session, deadline)` returns the status fields. A session with
  `no_directory` is shown only the items that apply everywhere, and a path named in its prompt
  selects none; `read_record` takes that flag instead of the old `cwd="/"` stand-in. `update_session()` writes the
  status around `source.update`, marks destinations, and turns `Unfinished` into a failure
  status; the three `handle_*` entry points keep their payload parsing and output shapes.
- **`in_force(day)` on the record value.** `config.records()` returns `Record` dicts that answer
  `in_force(day)`; serving, outside, the hook, `record status`, `check` and destinations call it.
- **`Inspect` in `install/inspect.py`.** One walk reads one agent's files into a state value
  (`present`, `entries`, `other`, `skills`, `output_style`, block state, text); plan, check and
  apply read it. `check.py` stops importing names from `install.py`.
- **Questions and primitives.** `store_questions` lives in `record/record.py` beside
  `store_words`; the shared primitives move to `extraction/primitives.py` with public names
  (`criteria`, `keep`, `leave_out`, `records`, `still_there`, `joined_text`, `tool_results`,
  `stops_on_an_unexpected_shape`).
- **`items_of(loaded, readings)`.** Builds `Item` values directly from the items ledger and the
  latest readings; `parse_body` stays for `record init` and `record import`.
- **Survey.** `tool-survey` for the delivery pipeline and the install inspection (2026-12-25)
  listed the installed skills, the library and the host CLIs; none covers Symphron's own
  hook and install internals, so both are built in the repository.
- **Codex identity.** `extract_codex` gives a message its message record's id and time always;
  the completed item only confirms the text. `Message` carries the completed item's id as an
  alias. `store_words` matches stored words ignoring `evidence`, and matches an incoming message
  against a stored one under the alias when the stored entry's id is the completed item's.

## Risks / Trade-offs

- Words ledgers written before this change hold Codex messages under the completed item's id.
  The alias lookup recognises them; a message whose id changed but which was stored without an
  alias cannot be told from a new one. Both are matched by the same session, agent and alias id.
- Moving the ledger path helpers changes many tests; they are updated to the `Ledgers` value.
- The delivery split moves code; the three agents' output strings and events stay byte-identical,
  and the hook tests cover them.

## Migration Plan

None: ledgers are read as they are; a stored Codex message under the completed item's id matches
through the alias on its next read.
