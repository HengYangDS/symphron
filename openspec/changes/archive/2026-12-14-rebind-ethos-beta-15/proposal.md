## Why

The owner widened the supply rule on 2026-12-14: every ETHOS-governed repository, ETHOS itself
included, moves its supply chain to the newest release, OpenSpec included. Symphron pins ETHOS
0.2.0-beta.14; 0.2.0-beta.15 was published on 2026-12-13 at 02:51 UTC, more than a day before this
change was written, and is the newest release of the product.

## What Changes

- The mise toolchain pins ETHOS 0.2.0-beta.15.
- `mise.lock` is regenerated for the three supported platforms.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The `toolchain` specification names the product and the way its version is declared, not the
release, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`.config/mise/config.toml` and `.config/mise/mise.lock`. beta.15 removes three surfaces the
repository does not use: `ethos land --release --tag`, `governance_context.agent_guidance.sections`,
and the docs gate's `plan-discoverability` dimension that `unindexed_plans` fed. `AGENTS.md` reads
`governance_context.agent_guidance.path`, which stays.

Out of scope: OpenSpec itself (Symphron pins none of its own and runs the host's 2.4.1, upgraded on
2026-12-14) and the release of a new Symphron version.
