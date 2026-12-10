## Why

A person who finds Symphron today gets a README with four install commands and two notes about
Hermes. It does not say what problem Symphron solves, how to write a record, how a reading gets
confirmed or corrected, how to tell whether it helps, or how a team shares it. Nothing shows the
whole path of one instruction from the person's words to an agent acting on it. Without that, the
repository can be installed but not adopted by someone who has not watched it being built.

## What Changes

- Add a one-page guide in English and in Chinese (`docs/en/guide.md`, `docs/zh/guide.md`): the
  problem, before and after, install from a release tag, the record and its configuration, daily
  use and the restatement convention, how to measure the effect, uninstall, and teams.
- Add a worked case in English and in Chinese (`docs/en/case.md`, `docs/zh/case.md`): one invented
  instruction through a correction, a compaction and a switch to another agent, with the
  projections Symphron prints at each step.
- Shorten the README's install section to links to the two guides, so the steps are written once.
- Give `docs/` and each language folder an index page, and each document the metadata the
  repository's documentation registry reads (subject, role, state, relations).
- Add a test that keeps the guides and cases derived from the product: the same files in each
  language, the README linking both guides, no version named in a guide, every relative link
  resolving, and every projection line in a case equal to what Symphron computes for that case.

## Capabilities

### New Capabilities

None: the guide describes capabilities that already exist.

### Modified Capabilities

- `publication`: the repository publishes a guide and a worked case in each language, and the
  case's projections are the product's own output.

## Impact

`docs/`, `README.md`, `CHANGELOG.md` (`[Unreleased]`) and one new test file. No module changes and
no release.
