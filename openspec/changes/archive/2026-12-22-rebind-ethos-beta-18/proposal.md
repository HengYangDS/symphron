## Why

The owner widened the supply rule on 2026-12-14: every ETHOS-governed repository, ETHOS itself
included, moves its supply chain to the newest release. Symphron pins ETHOS 0.2.0-beta.15;
0.2.0-beta.18 was published on 2026-12-22 and is the newest release. beta.18 accepts the optional
`[screen]` section in `.ethos/profile.toml`, which the `screen-surface` Change left undeclared
until a release accepts it.

## What Changes

- The mise toolchain pins ETHOS 0.2.0-beta.18; `mise.lock` is regenerated for the three supported
  platforms.
- `.ethos/profile.toml` declares `[screen] modules = ["src/symphron/screen/"]`, so the paradigm
  scan's `screen-output` and `structured-logging` obligations name only files outside that
  package.
- The repository runtime is rebound to beta.18.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The screen specification already requires that only the screen package writes the screen;
the declaration records where that package lives, and the toolchain specification names the
product and the way its version is declared, not the release, so `.openspec.yaml` sets
`skip_specs: true`.

## Impact

`.config/mise/config.toml`, `.config/mise/mise.lock`, `.ethos/profile.toml`, and the host's runtime
binding. Out of scope: the release of a new Symphron version.
