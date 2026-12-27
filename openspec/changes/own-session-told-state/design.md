## Context

`context_of` builds the held dict (`record`, `items`, `unread`, `waiting`, optional `shown`,
optional `prompt`), `session_state.held` re-validates the same keys after reading the file, and
`context_of` applies the `every_turn` trim by hand.

## Goals / Non-Goals

**Goals:** one owner for the held value's shape, its file and the `every_turn` rule; context
passes values, not a dict; existing files and behaviour unchanged.

**Non-Goals:** no change to `write_json`, `place`, `reach` or status files; no change to the
delivery store or the projection; no new state file.

## Decisions

- **Value:** `Told` is a frozen dataclass in `session_state.py` with `record: str`, `items:
  dict`, `unread: str`, `waiting: list[str]`, `shown: list[str] | None = None`, `prompt:
  str | None = None`. `to_dict()` writes the current keys (`session` added by `hold`), and
  `from_dict` parses and raises `ValueError` on any wrong field, so `held` returns `None` as
  it does today.
- **Every-turn rule:** `held(home, agent, session, name, every_turn=False)` returns a `Told`
  with only `prompt` set when `every_turn` is true.
- **Consumers:** `context_of` reads attributes (`told.items`, `told.shown`, ...) and passes
  `told.prompt`, `told.waiting`, `told.unread` to the helpers; `trouble` takes `Told | None`.
  `changes` and `destinations.section` keep their list and dict arguments.

## Risks / Trade-offs

- `Told.from_dict` must accept exactly the keys the previous writer produced; a test writes a
  held file with the old keys and reads it back through `held`.
- Callers that passed `{}` for "nothing told" now pass `None`; tests and `context_of` are
  updated in the same change.
