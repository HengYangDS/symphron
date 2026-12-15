# Design

## Context

ETHOS fixes the branch roles: release `main`, accepted `dev`, candidate `candidate/dev`. The release
binding declares the one open setting, `[release] mirror`. Symphron's binding declares none, so the
mirror reads `independent`: the release branch advances only through `ethos land --release`, which
refuses here because version 0.4.0's tag already names an object, and the reference-transaction hook
refuses every other move of `refs/heads/main` with `release_ref_move_no_ref_intent`. The three other
ETHOS-governed repositories on this host declare `mirror = "accepted_ff"`; `dmgr` also names `main`
and `dev` in `[protected_refs]`. Both forges already serve `main` as their default branch here.

## Goals / Non-Goals

**Goals:**

- `main` follows `dev` the way it does in those repositories, so accepted work reaches the release
  branch without inventing a version for it.

**Non-Goals:**

- Cutting a release. A release still needs its own version, changelog section and proof; this change
  only stops the branch from being unreachable between releases.
- Changing what the package does, or any test, version or changelog entry.

## Decisions

- Declare `mirror = "accepted_ff"` rather than keep `independent` and prepare a release. A release
  would move `main` once and then stop again; the question here is how the branch advances between
  releases, which the mirror setting answers directly. The alternative was rejected because it
  answers a different question at a higher cost.
- Declare `[protected_refs] branches = ["main", "dev"]` as `dmgr` does, so the binding states which
  branches are protected instead of leaving it to each forge.
- Put the obligation in `publication`: that capability already owns what `.ethos/release.toml`
  declares, and the requirement is falsifiable through accepted closeout and a release.
- ETHOS owns acceptance; the repository owns only the declaration, in the file the other
  repositories declare it in. The declaration states the form and admitted operations move the refs.

## Risks / Trade-offs

- The first accepted closeout after this lands moves `main` across 52 commits → they are the same
  objects `dev` already holds and both forges serve, so the move is a fast-forward, not a rewrite.
- A release still refuses while `VERSION` names a version whose tag exists → this change does not
  alter that, by design; preparing the next version stays a release's job.
