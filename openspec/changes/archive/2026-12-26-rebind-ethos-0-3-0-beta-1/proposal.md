## Why

ETHOS 0.3.0-beta.1 was published on 2026-12-26 at 00:12:51 UTC as a pre-release, tagged
`v0.3.0-beta.1` (annotated tag `c2788643`, peeling to `c007b0881`), with the release declaration
`ethos-0.3.0-beta.1.mise.toml`. The owner's rule R-68 asks every governed repository to move its
pin to each new ETHOS release at once. The same release carries the shared rule of Change
`measures-serve-their-outcome` (the design rule on derived measures and protected outcomes), and
the owner's C-48 asks the fleet's third-party supply to move to its latest stable release. This
repository pins ETHOS 0.2.0, uv 0.13.15, ruff 0.17.6 and OpenSpec 2.4.1.

## What Changes

- Move `"github:HengYangDS/ethos"` in `.config/mise/config.toml` from 0.2.0 to 0.3.0-beta.1 and
  regenerate `.config/mise/mise.lock` with native `mise lock` for the three declared platforms.
- Move the third-party tools to their latest stable releases admitted by the 24-hour release age:
  uv 0.13.15 -> 0.14.0, ruff 0.17.6 -> 0.17.8, `github:Fission-AI/OpenSpec` 2.4.1 -> 2.4.2; and
  update `uv.lock` (pygments 2.21.0 -> 2.21.1).
- Apply the paradigm repair (`ethos lane repair-paradigm --apply`) so `openspec/config.yaml`'s
  design rules begin with the new shared design rule on derived measures and protected outcomes.
- Rebind the repository runtime to 0.3.0-beta.1 through `ethos hook install`.
- Record the move under `Unreleased` in `CHANGELOG.md`.

**BREAKING**: none. No command, output or profile section changes.

Out of scope: the release of a new Symphron version; any behaviour change in `src/` or
`openspec/specs/`; the publication to the forge and the Lane's retirement, which follow landing.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The toolchain specification names the product and how its version is declared, not the
release; `.openspec.yaml` sets `skip_specs: true`.

## Impact

`.config/mise/config.toml`, `.config/mise/mise.lock`, `openspec/config.yaml`, `uv.lock`,
`CHANGELOG.md`, and the host's runtime binding.
