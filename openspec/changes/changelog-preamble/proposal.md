## Why

On 2 December 2026 the owner decided that every governed changelog's preamble names Keep a
Changelog and Semantic Versioning by name with unversioned links, in one sentence ETHOS declares
once, and that no entry records a switch of format version. ETHOS 0.2.0-beta.14 holds that sentence
in its repository paradigm and reports a `changelog-preamble` gap. This repository's changelog
no preamble at all; the file opens directly on `[Unreleased]`, so the report names the gap on every head.

## What Changes

- The Changelog gains the one sentence ETHOS declares — The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow
[Semantic Versioning](https://semver.org/). — while the title and the entries that follow stays as it is.
  The requirement keeps local sentences around the declared one.
- No released entry is rewritten.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The changelog's structure, its entries and the repository's behaviour stay as they are; only
the preamble changes, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`CHANGELOG.md` alone. No source, test, gate or CI file changes. `tasks.md` is the sole progress
ledger.

Out of scope: the format version the repository follows (the paradigm owns it), the released
entries, and every other governed repository's preamble.
