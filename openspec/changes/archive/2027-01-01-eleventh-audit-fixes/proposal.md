## Why

An eleventh audit of `1c16629` read the source in five shards and reported 17 findings (0
Critical, 2 Important, 15 Minor), each with a reproduced input and wrong result. Important ones:
the TOML config scanner splits lines with `str.splitlines()`, which breaks at U+0085, U+2028 and
U+2029 that TOML allows inside strings and comments, so `record extend` can rewrite text inside
a comment or string while leaving the real `until` unchanged and can accept an inline `record`
array; and the Hermes YAML editor accepts a `hooks:` value whose next line merely contains a
colon (a flow mapping or a scalar like `http://example`), so apply writes invalid YAML.

## What Changes

- Record core: split TOML lines only at `\n` (stripping a trailing `\r`) in `config.py`; refuse
  a non-string or empty `sha256` in `set_destination` with `DestinationFault`; skip a row of
  another kind in the words and questions ledger and index only rows with a key in
  `_Committed.add`; convert long numeric CLI arguments inside `try`/`except ValueError` and
  report a refusal (or `RedactionUnavailable`).
- Record view: read a prompt path wrapped in backticks, bold, brackets or adjacent to sentence
  punctuation, and every `](` link; stop a field continuation at `*`, `+` and numbered list
  starts.
- CLI and delivery: hold the prompt's time when the projection fails at a prompt; count
  `behind` from the read's real start on an expired deadline; treat a non-stamp `updated_at`
  as not later than the prompt; treat an empty Hermes `cwd` as no directory; report the real
  arguments for `symphron --json`.
- Extraction: require Codex turn, message and item ids to be non-empty strings; mark a chat
  `own` only when the latest session states a chat id equal to its user id.
- Install: require a real block-mapping key on the line after `hooks:`; name no program for
  `case`, `for`, `in` and `esac`; refuse a tab-indented top-level `hooks:` key; treat a Hermes
  store without the criteria columns as having no chats in `hermes_chats`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,delivery,extraction,install,cli}` and `tests/`,
within each file's 500-code-line limit.
