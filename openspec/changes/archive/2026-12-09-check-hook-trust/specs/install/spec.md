## ADDED Requirements

### Requirement: The check reports whether each agent will run Symphron's entries

For each Codex and Hermes entry that is present, `--check` SHALL also report whether that agent will
run it: Codex's trust status as Codex's own app-server lists it, and Hermes's consent from its
allowlist or its `hooks_auto_accept` setting. A state it cannot read within the deadline SHALL be
reported as unread with the reason. It reads only consent the agents keep on disk. The check SHALL
grant no trust and no approval, and SHALL name the step the person takes.

#### Scenario: Codex has not trusted an entry

- **WHEN** Codex lists Symphron's entry for an event as `untrusted` or `modified`
- **THEN** the check reports that status for the event and names the step that trusts it in Codex,
  and Codex's trust is unchanged

#### Scenario: Codex does not list an entry the file holds

- **WHEN** the hooks file holds Symphron's entry for an event and Codex lists no such entry
- **THEN** the check reports the event as `not listed`

#### Scenario: Codex cannot be asked

- **WHEN** `codex` is not on `PATH`, exits or refuses the request, does not answer within the
  deadline, or answers in a shape the check does not know
- **THEN** each present Codex entry is reported unread with the reason, no process the check
  started is left running, and the rest of the check is reported as before

#### Scenario: Hermes has not approved an entry

- **WHEN** Hermes's allowlist holds no approval for Symphron's command under an event and its
  configuration does not accept hooks automatically
- **THEN** the check reports the event as `not approved`, names the step that approves it in
  Hermes, and the allowlist is unchanged

#### Scenario: Hermes accepts hooks automatically

- **WHEN** `hooks_auto_accept` is true, or a quoted `1`, `true`, `yes` or `on`, and the pair is not
  yet approved
- **THEN** the check reports the event as `auto-accept`

#### Scenario: Hermes's consent cannot be read

- **WHEN** the allowlist is not JSON, not an object, or its `approvals` is not a list, or the
  `hooks_auto_accept` value has a shape the check does not read
- **THEN** each entry that is neither approved nor accepted automatically is reported unread with
  the reason
