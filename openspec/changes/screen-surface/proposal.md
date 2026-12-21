# Proposal

## Why

ETHOS's repository paradigm reports four Screen Surface gaps on symphron's `dev` at `f5a0a2e`:
one module writes screen output outside a presentation module (`src/symphron/cli.py`) and three
write diagnostics to standard error outside a structured logger (`cli.py`,
`record/destinations.py`, `record/item_cli.py`). Each command builds its own text and its own
compact JSON: `install --json` and the hook output are compact, the other commands have no JSON
form, and a refusal goes to standard error as a plain prefixed line. The same result therefore
reads differently from one command to the next, and a program that wants the facts has to parse
human text.

## What Changes

- **One presentation module.** A new `screen` capability package derives both renderings of a
  command's result — a human frame for a person and a JSON document for a program — from one
  result value. No command formats its own screen text or JSON, and no module outside the package
  writes standard output or standard error.
- **The human frame.** It names the command and its state (`ok`, `waiting`, `refused`) first, then
  each reason, then the next command or the fix. Labelled fields align in one column and, on a
  terminal, wrap to the display width counting East Asian wide characters as two cells. Colour is
  written only on a terminal with `NO_COLOR` unset and `TERM` not `dumb`. A refusal states one
  problem as title, evidence, impact and fix.
- **The JSON document.** Every command accepts `--json`: standard output then holds one JSON
  object with two-space indent, keys in declared order, one trailing newline, opened by
  `schema_version` and `ok`, and a `problem` object on a refusal. `install --json` keeps its report
  keys after that header. The hook commands keep the client's own protocol object, without the
  symphron header.
- **Structured logs.** Diagnostics go to standard error through Python's `logging`, configured
  once in the presentation module: human-readable on a terminal, one JSON object per line
  otherwise, with `LOG_FORMAT` overriding the choice.
- **BREAKING for human output.** The text a person sees changes shape, and a refusal is written to
  standard output instead of standard error, still with a non-zero exit status. A script that
  matched the old human text must read `--json` instead.
- **Package shape.** The `structure` specification adds `screen` to the capability packages.

Out of scope: declaring `[screen].modules` in `.ethos/profile.toml`. The pinned ETHOS
(0.2.0-beta.15) rejects the `[screen]` section, so the declaration waits for a release that accepts
it; the package is laid out so that adding the declaration is the only step left.

## Capabilities

### New Capabilities

- `screen`: how every command presents its result as a human frame or a JSON document, how a
  refusal is stated, how the hook commands write the client protocol, and how diagnostics are
  logged.

### Modified Capabilities

- `structure`: `Every module belongs to one capability package` adds `screen` to the packages a
  module may belong to.

## Impact

Source: new `src/symphron/screen/` package; `cli.py`, `record/destinations.py`,
`record/item_cli.py`, `record/item_commands.py` (`list_items` returns the item facts instead of
formatted lines). Tests: new presentation tests (JSON document, human frame, layout and colour,
logger format, hook output) and the shape test that no module outside `screen` writes the screen;
existing command tests updated for the new output. Documentation: both guides and both cases. No
record, ledger, destination or hook protocol format changes; `.ethos/profile.toml` is unchanged.
