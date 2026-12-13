## Why

Since `0.3.0` (2026-12-10), the Changes on `dev` added `record init` and `record status`, records in force by place and by conversation, the guide and the worked case in English and Chinese, a cheaper end-of-turn update, and a projection that states its times in the host's local time. None of it is in a release. `v0.3.0` points at a commit made before the guide landed, so the install line the guide gives, `uv tool install "git+https://github.com/HengYangDS/symphron@<tag>"`, has no tag that holds the guide itself.

A person who follows that line also cannot ask the command which release they now have: `symphron --version` prints the hook's usage line and exits 2.

## What Changes

- `symphron --version` prints `symphron <version>`, the version of the installed package as its metadata states, and exits 0. Run from a source tree that is not installed as a package, it says that the version is unknown and exits 1.
- The guide's install step, in English and in Chinese, ends by running `symphron --version` to confirm that the release installed is the one the tag names.
- Set the version to `0.4.0` in `VERSION`, `pyproject.toml` and `uv.lock`, and record in `CHANGELOG.md` under `[0.4.0]`, dated the release day, what landed since `0.3.0`, including the new flag.
- Release the accepted head under the tag `v0.4.0` and publish it to both declared peers.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the installed command states the version of its release.

## Impact

- `src/symphron/cli.py` and a new test of the flag.
- `docs/en/guide.md` and `docs/zh/guide.md`: one line in the install step.
- `VERSION`, `pyproject.toml`, `uv.lock`, `CHANGELOG.md`.
- The Python range (`>=3.14,<3.15`) does not change.
