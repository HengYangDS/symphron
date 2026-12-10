# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- A guide and a worked case, in English and Chinese, under `docs/`: what Symphron solves, how to
  install it from a release tag, write a record, confirm or correct a reading, measure the effect and
  uninstall, and one invented instruction followed through a correction, a compaction and a switch
  of agent. The README links them in place of its own install steps.

### Changed

- `README.md` names the public repository only: the sentence giving the organization's GitLab
  location is gone, since a public reader cannot open it and the publication declaration already
  names that peer.

## [0.3.0] - 2026-12-10

### Added

- The Codex delivery: a hook entry, `symphron hook codex`, puts the record's projection in front of
  the model when a session resumes or compacts and at every prompt, and updates the ledgers from the
  session's transcript at the end of each turn; it never blocks a turn or hides a failure.
- The Hermes delivery: a hook entry, `symphron hook hermes`, does the same through Hermes's
  `pre_llm_call` and `post_llm_call` shell hooks, reading the session's own store.
- `symphron install`: a read-only plan by default, `--apply`, `--uninstall` and `--check` for every
  agent's entries and for the reply-form block in Codex's `AGENTS.md` and Hermes's `SOUL.md`. It
  records each file's bytes before writing, restores them if a run fails part-way, and writes
  Hermes's entries by editing only its `hooks:` block.
- `--check` reports whether Codex has trusted and Hermes has approved each entry, names the step to
  take where one waits on the person, prints the records folder it read, and says that Hermes's
  hooks run in its gateway, whose environment selects that folder.

### Changed

- The supported Python is now `>=3.14,<3.15`; `0.2.0` admitted `>=3.12`. On 3.12 or 3.13, stay on
  `0.2.0`.
- A Codex session that had a scheduled automation run is read: the prompt the scheduler hands the
  model is left out as injected content instead of stopping the extraction.
- The README and `pyproject.toml` carry one description of the project, and the README points to
  this file for releases.

## [0.2.0] - 2026-12-08

### Added

- The record body: the Markdown list read by its grammar, so the person or an agent edits the body
  and the program keeps each item's reading as a version.
- The agreement state of every stored reading, computed from the words ledger, the question log and
  the readings ledger, with the evidence of each confirmation, correction and approval.
- The projection: the record shown to an agent in two columns within a character budget, a quote
  counted as the person's words only where it is a verbatim part of a stored message, and the levels
  the conventions mark as never cut never cut.
- The Claude Code delivery: a plugin whose end-of-turn hook updates the ledgers and whose prompt hook
  puts the projection in front of the session; a failure is shown in place of the projection and
  never blocks a turn.

### Changed

- Storing words scans only messages not stored yet, and stored ones that held a secret, so an
  end-of-turn update fits inside a hook's timeout.

## [0.1.0] - 2026-12-07

### Added

- Claude Code session extraction: each message with the evidence of who sent it, including the question a control option belongs to, steers and branch copies.
- Codex session extraction: each message with the evidence of who sent it.
- Hermes session extraction: the person's questions, steers and branch copies, with the question a button reply belongs to.
- A client version outside the checked list is counted, and the run continues.
- The Codex delivery check: an installed plugin reports the lifecycle event that ran, only in directories the person enabled, and never blocks a turn.
- The record's append-only ledgers: the person's words and the questions they were shown, with any change visible, and redaction before storage.
