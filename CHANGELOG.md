# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
