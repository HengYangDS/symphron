## Why

ETHOS fixes the branch roles: release `main`, accepted `dev`, candidate `candidate/dev`. The release
binding declares the one open setting, `[release] mirror`. This repository's binding declares none,
so the mirror stays `independent`: `main` is treated as a release branch of its own.
`ethos land --release` refuses with `release_tag_already_exists`, because the version is 0.4.0 and
`v0.4.0` already names another object, and the release tag is what an independent branch advances on.
The reference-transaction hook refuses every other move of `refs/heads/main` with
`release_ref_move_no_ref_intent`. `main` therefore cannot follow `dev` at all.

The other ETHOS-governed repositories on this host declare `[release] mirror = "accepted_ff"`, where
accepted closeout first aligns the protected branches, so `main` follows `dev` and a release creates
the version's tag on that head without moving either branch. `dmgr` also names `main` and `dev` in
`[protected_refs]`. Both forges already serve `main` as their default branch here.

## What Changes

- `.ethos/release.toml` declares `[release] mirror = "accepted_ff"`, so accepted closeout aligns
  `main` to `dev` and a release creates the version's tag on that head without moving a branch.
- `[protected_refs]` names the branches `main` and `dev` as protected, as `dmgr` declares them.
- Nothing in the package, its behavior, its tests or its version changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the release branch follows the accepted branch, and both are declared protected.

## Impact

- `.ethos/release.toml` only. No runtime code, test, version or changelog entry.
