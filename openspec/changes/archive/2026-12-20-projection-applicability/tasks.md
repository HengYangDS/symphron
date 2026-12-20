# Tasks

## 1. Specification

- [x] 1.1 Write the `record` and `delivery` capability deltas under `openspec/changes/projection-applicability/specs/` and pass `openspec validate --all --strict`.

## 2. Item applicability

- [x] 2.1 Add failing tests in `tests/test_item_applicability.py`: `item add --applies` writes the patterns and the body shows `- Applies to:`; `item change --applies` replaces them and `--everywhere` clears them; both flags together, an unchanged value, an empty, comma, tilde or line-break pattern and `--field Applies to=...` are refused without writing; `item change` on another field keeps the patterns; `item split` children inherit them; importing a body with `Applies to` keeps them; a malformed `applies` entry stops the load; `item list` prints each item with its applicability.
- [x] 2.2 Implement `applies` in `record/items.py` (validation, render, import), `record/item_commands.py`, `record/item_fields.py`, `record/item_cli.py`, `record/registry.py` and `conventions.toml` (`applies_label`).
- [x] 2.3 Run the item tests and the full test suite; all pass.

## 3. Projection selection

- [x] 3.1 Add failing tests in `tests/test_projection_applicability.py`: an item without applicability is always selected; a pattern covering the session directory selects the item and a sibling does not; a pattern meeting a path named in the prompt selects it, with relative prompt paths resolved against the session directory and trailing punctuation dropped; a prompt naming a directory selects an item that applies to a file under it; a relative pattern resolves against the record's repository root; a bare filename is not a path; with no directory and no prompt every item is selected; the not-selected header line names the count and `item list`; the budget applies to the selected items only.
- [x] 3.2 Implement selection and the not-selected header line in `record/view.py` and the `Projection.not_selected` field.
- [x] 3.3 Run the view tests and the full test suite; all pass.

## 4. Hook inputs

- [x] 4.1 Add failing tests in `tests/test_hook_applicability.py`, `tests/test_hook_codex.py` and `tests/test_hook_hermes.py`: a prompt's directory and text reach the projection; a session start uses the directory without a prompt; Hermes uses `cwd` and `extra.user_message`.
- [x] 4.2 Pass `cwd` and `prompt` through `delivery/hook.py` into `project()`.
- [x] 4.3 Run the hook tests and the full test suite; all pass.

## 5. Documentation

- [x] 5.1 Update the record section of `docs/en/guide.md` and `docs/zh/guide.md`: the `--applies` and `--everywhere` flags, `Applies to`, `item list`, and the projection's selection and not-selected line.
- [x] 5.2 Run the guide tests, the full test suite, the linter and the formatter; all pass.
