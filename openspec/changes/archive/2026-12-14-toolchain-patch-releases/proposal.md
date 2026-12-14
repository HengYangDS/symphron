## Why

The weekly supply audit of 2026-12-14 read two pinned tools behind their newest stable release:
Python 3.14.10 against 3.14.11 on the same 3.14 line, and uv 0.13.13 against 0.13.15. Both newer
releases are more than a day old: uv 0.13.15 was published on 2026-12-12 at 10:36 UTC, and every
python-build-standalone release since 20261208 carries 3.14.11, the newest, 20261211, published on
2026-12-11 at 16:06 UTC.

## What Changes

- The mise toolchain pins Python 3.14.11 and uv 0.13.15.
- `mise.lock` is regenerated for the three supported platforms; `uv.lock` is checked with the new
  uv and changes only if uv rewrites it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The `toolchain` specification names the supported range and one pinned release inside it,
not the release itself, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`.config/mise/config.toml`, `.config/mise/mise.lock`, and `uv.lock` if uv rewrites it. No source,
test or document changes. `tasks.md` is the sole progress ledger.

Out of scope: Python 3.15 (outside the declared range), the ETHOS pin, and the release of a new
Symphron version.
