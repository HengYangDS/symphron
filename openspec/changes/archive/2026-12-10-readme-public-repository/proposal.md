## Why

`README.md` names the organization's GitLab location, `dig/misc/tools/agent-collaboration/symphron`,
on the page GitHub serves to everyone. The base layer keeps private-class network addresses out of
shared content, but a forge's project path sits outside that rule: the 2026-11-05 Change
`peer-address-boundary` left peer hosts and project paths to a later Change. Nothing refused this
one. A public reader cannot open that location, and publication already declares both peers in
`.ethos/release.toml`.

## What Changes

- `README.md` names the public repository only; the sentence naming the GitLab subgroup path goes.
- `CHANGELOG.md` records the removal under `Unreleased`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the README names the public distribution location and carries no other peer's
  project path.

## Impact

- `README.md` and `CHANGELOG.md` only.
- `.ethos/release.toml` keeps both peers by remote name; a peer's address stays in Git config.
- Archived Change files keep their text; the base layer treats history as disclosed.
