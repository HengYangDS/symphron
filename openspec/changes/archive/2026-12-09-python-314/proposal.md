## Why

The repository declares Python 3.12 as its floor, while the other repositories its owner keeps on
this host declare `>=3.14,<3.15` and pin 3.14.10. The owner asked for Symphron to match them and has
said that 3.15 is not to be considered. The suite, the proof and the lock all run on a 3.12
interpreter today, so the floor the repository states and the interpreter it is checked on would
both have to move together.

## What Changes

- `pyproject.toml` declares `requires-python = ">=3.14,<3.15"`, and `uv.lock` is regenerated for it.
- The mise toolchain pins Python 3.14.10, and `mise.lock` is regenerated; the `check` task runs the
  suite with `python3.14`.
- `AGENTS.md` and `README.md` name 3.14 where they named 3.12.
- The Codex adapter's `deliver.py` keeps its syntax: its hooks run it as the system `python3`, which
  is outside the package's range.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `toolchain`: the supported interpreter range is declared once, and the pinned interpreter lies in
  it.

## Impact

- `pyproject.toml`, `uv.lock`, `.config/mise/config.toml`, `.config/mise/mise.lock`, `AGENTS.md`,
  `README.md`.
- No source behaviour changes; the suite runs unchanged on 3.14.
