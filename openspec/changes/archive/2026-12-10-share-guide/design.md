## Context

The product form of 2026-11-19 defines what is shared: a git repository holding instructions, each
agent's native manifests, one command and an invented case, without the person's own words. The
command exists (`symphron install`). The instructions and the case do not: the README carries four
install commands and two notes. The owner decided on 2026-12-10 that the shared package is this
repository rather than a second one, so the guide and the case go in here and follow its versions.

## Goals / Non-Goals

**Goals:** a guide a person can adopt Symphron from without this machine, in English and Chinese; a
worked case whose projections are what Symphron prints; install steps written in one place; a test
that keeps the case and the guides in step with the product.

**Non-Goals:** the stale plugin manifests under `adapters/` and `.agents/plugins/` (local-checkout
leftovers, a later Change either makes them installable from a release tag or retires them); a
command that checks a tree for the person's words before sharing; team channels such as managed
settings or third-party distributors; a release.

## Decisions

- **The guide lives in `docs/<language>/`, one file set per language.** Each language is a peer, not
  a translation of the other, and the test fails when one language gains a file the other lacks.
- **The README links the guides and keeps no install steps.** Two copies of the steps would drift;
  the README keeps the description, the changelog pointer, the test command and the licence.
- **The guide names no version.** The install line takes `@<tag>` and points to `CHANGELOG.md` for
  the tags, as the README already does, so a release never leaves the guide out of date.
- **The case's projections are computed in the test, not copied by hand.** The test builds the
  case's invented record and ledgers with the same helpers the state and view tests use, runs
  `project` at the three steps the case shows, and compares each step with the case's projection
  block for that step, in order (the record path shortened to `~/notes/record.md`). The first block
  holds the whole projection; the later two hold only the two sections, since the header repeats.
  A whole-block comparison names a stale or added line and a step left without its block, which a
  check that each printed line appears somewhere in the case would miss (independent review,
  2026-12-10).
  Surveyed first (`tool-survey`, 2026-12-10): the local skills, the skills market and the agent-native
  CLI catalogue hold nothing that checks documentation against program output. The usual tools for
  it, `doctest`, `pytest-markdown-docs` and `cog`, either run code blocks written in the document or
  regenerate blocks in place; here the case shows selected lines from three steps of one invented
  history built with the suite's own fixtures, the project has no dependencies and runs `unittest`,
  so one test file over the existing helpers is the smaller part.
- **The restatement convention is documented, not built.** The markers and phrases the state reads
  already exist in `conventions.toml`; the guide gives a convention a person puts in their own reply
  form or instruction file, and links the conventions for the exact phrases.

## Risks / Trade-offs

- The case's record text is duplicated between the case and the test. The test fails if they drift
  in any projected line, which is the part a reader relies on; the record body in the case is
  checked only through the projection it produces.
- Publishing makes the guide public with the repository. Every file was checked before the Change
  for a run of twelve units matching the person's recorded words, for private names and paths, and
  with `gitleaks`; none was found.
