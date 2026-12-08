## Context

`.config/mise/config.toml` is the repository's one toolchain owner: it pins Python, uv, gitleaks and ETHOS, and its lock carries a checksum for each tool on each platform `mise lock` resolves. Without a declared platform list, `mise lock` resolves every platform a tool publishes, which is how Windows and musl entries entered the lock.

## Goals / Non-Goals

**Goals:**

- The repository runs on the current ETHOS release.
- The lock holds exactly the declared platforms.

**Non-Goals:**

- Changing the Python floor or any other tool version.
- Adding CI.

## Decisions

- Declare `lockfile_platforms` in the `[settings]` table of `.config/mise/config.toml`, with the same three platforms that `dmgr` and `aigw-cli` declare, so one list governs what `mise lock` writes; `mise lock` with no platform flags then reads it.
- Keep `linux-x64`: a GitHub runner may run x86 Linux, which the fleet's platform rule allows there.
- Regenerate the lock with `mise lock` rather than editing it, so every checksum comes from the release's own assets and attestation.

## Risks / Trade-offs

- A newer ETHOS runtime may judge the repository more strictly than beta.11; the lane's full proof on the new pin shows any new gap before landing.
