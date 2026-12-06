## Context

ETHOS compiles a repository's publication peers only from the `publication` table of `.ethos/release.toml`; a repository without that file has no peers, and both `ethos publish` and `ethos land --release` stop on it. The two commands read different parts of the same file: publication peer rows for the push, and the release binding for the branch roles and tags.

Symphron has two forges. The GitHub repository is public and was created on 2026-12-07 after a check that no real person's words or local paths are in the tree. The GitLab project is private in the group `dig/misc/tools`, as the other tool repositories are. Neither forge runs continuous integration for this repository yet.

## Goals / Non-Goals

**Goals:** declare both peers so one command publishes `dev` to both and a release tag to both; give the first release an exact version and changelog entry; keep the declaration the only place peers are named.

**Non-Goals:** continuous integration on either forge (the person's decision is that CI, when added, runs ARM macOS on GitLab and may add Linux on GitHub); a signed package distribution; any change to the extraction or delivery code.

## Decisions

- **Peers are declared as `repository` and `publication` capabilities, without `ci_cd`.** ETHOS requires a declared CI surface file when `ci_cd` is present, and neither forge has one yet. The capability is added by the change that adds the first workflow.
- **GitLab is `organization_collaboration` and private; GitHub is `public_distribution` and public.** This is how the other governed tool repositories declare the same pair, and it matches where each project was created.
- **Release tags `v*` are protected.** ETHOS refuses a release that does not protect its tag namespace.
- **The first version is `0.1.0`.** The three landed changes are the first usable piece; `VERSION`, `pyproject.toml` and the changelog carry the same number, and the release mirror keeps its default `independent`.

## Risks / Trade-offs

- A public GitHub repository exposes whatever the tree holds. The pre-publication check for real-person words, local paths, emails and session records was run before the repository was created; a later commit can still add one, so the same check belongs to any change that touches fixtures.
- The GitLab group path is recorded in the remote and in this change; if the group moves, the remote name stays and only its URL changes.
