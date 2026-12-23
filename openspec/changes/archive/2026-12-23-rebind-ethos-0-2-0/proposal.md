## Why

The owner widened the supply rule on 2026-12-14: every ETHOS-governed repository, ETHOS itself
included, moves its supply chain to the newest release. Symphron pins ETHOS 0.2.0-beta.18;
0.2.0 was tagged and published on 2026-12-23 (tag `v0.2.0`, commit `4521849e0`), and the owner
approved moving every governed repository to it on 2026-12-23 15:24.

## What Changes

- The mise toolchain pins ETHOS 0.2.0; `mise.lock` is regenerated for the three supported
  platforms.
- The repository runtime is rebound to 0.2.0. `.ethos/profile.toml` already declares the
  `[screen]` section, so it is unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No behaviour stated by a capability changes; the toolchain specification names the product
and the way its version is declared, not the release, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`.config/mise/config.toml`, `.config/mise/mise.lock`, and the host's runtime binding. Out of scope:
the release of a new Symphron version.
