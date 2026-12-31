## Why

A tenth audit of `719dbf3` read the source in five shards and reported 22 findings (0 Critical,
6 Important, 16 Minor), each with a reproduced input and wrong result. Important ones: the TOML
config scanner does not understand multi-line strings or nested arrays, so `record extend` can
rewrite text inside a string or refuse a valid table; an indented bold grammar field in a body
joins the open field and its quote is projected as the person's verified words; a bold field
with two spaces after `- ` is silently dropped; `record import`/`render` take `--json` as the
value of `--record`; a continued Codex read stops on a valid log and never advances; and
uninstall follows a symlink written through a parent directory or one re-pointed after apply.

## What Changes

- Record core: track TOML multi-line strings and bracket depth in the config scanners; keep the
  inner failure's `impact` in `registry.declare`.
- Record view: refuse an indented bold grammar field joining an open field; read bold fields
  after two or more spaces; check a Plan on every level that states one; cut only a Markdown
  link prefix in prompt paths; end an English sentence at a period before a closing quote or
  bracket; keep excerpt quotes balanced when truncating.
- CLI and delivery: validate `record import`/`render` arguments with the shared parser;
  quote only the same agent's and session's messages in the destination section; include the
  changed block's items in the relation set of changed lines.
- Extraction: carry a completed Codex item of another waiting message instead of stopping mid
  read; stop an assistant record whose message role is `user`; judge a repeated shown assistant
  record by its shown text; validate injected and copied Codex messages; give Hermes clarify
  responses a position; validate left-out Hermes rows' content and steer wrapper; fix the spec
  wording on a completed item's returned id and time.
- Install: record the resolved path at apply and refuse a link whose target differs; name no
  operand as the program for `env -S`, `set`, `trap` and `export`; name a foreign Hermes entry
  written in flow style.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,delivery,extraction,install,cli}` and `tests/`,
within each file's 500-code-line limit.
