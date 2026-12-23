## ADDED Requirements

### Requirement: The check says where an entry is trusted in Codex

When a Codex entry is not trusted, the step the check names SHALL say to start Codex in a folder that it
already trusts.

#### Scenario: An untrusted entry

- **WHEN** Codex lists one of Symphron's entries as not trusted
- **THEN** the step names a folder that Codex already trusts, and `/hooks`
