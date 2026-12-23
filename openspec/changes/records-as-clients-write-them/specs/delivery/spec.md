## MODIFIED Requirements

### Requirement: The hooks give the projection the session's directory and the prompt's text

On each delivery the Claude Code, Codex and Hermes hooks SHALL pass the session's current
directory and, when the event carries a prompt, its text into the projection. Claude Code and
Codex SHALL pass the payload's `cwd`, and its `prompt` on `UserPromptSubmit`; a session start that
resumes, clears, compacts or forks SHALL pass `cwd` and no prompt. Hermes SHALL pass the directory
its store states and `extra.user_message` of `pre_llm_call`. A value that is not text SHALL be passed as none.

#### Scenario: A Claude Code prompt

- **WHEN** a Claude Code prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Claude Code resumed session

- **WHEN** a Claude Code session starts with `resume`, `clear`, `compact` or `fork`
- **THEN** the projection selects by the payload's directory and no prompt text

#### Scenario: A Codex prompt

- **WHEN** a Codex prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Hermes turn

- **WHEN** Hermes `pre_llm_call` carries `extra.user_message` and the store states the session's directory
- **THEN** the projection selects the items that apply to that directory or to the paths the message names

## ADDED Requirements

### Requirement: A Hermes conversation has the directory its store states

The Hermes hook SHALL take a conversation's working directory from the client's session store, because
the client runs the hooks of all conversations in one process and states that process's directory. The
payload's directory SHALL count only when there is no store, no such column or no row for the session.

#### Scenario: A payload that names the client's own directory

- **WHEN** the store states a directory inside a record's scope and the payload names the client's own
- **THEN** the hook serves the session, the projection selects the items of the stored directory, and the
  end of the turn stores the session's words

#### Scenario: A session without a directory

- **WHEN** the store holds the session's row and states no directory, as for a messaging channel
- **THEN** only a record that names the session and declares no scope serves it; when there is none and a
  record declares a scope, the first turn says that no directory is known and nothing said is stored

#### Scenario: No row or no store

- **WHEN** there is no store, or it has no such column or holds no row for the session
- **THEN** the payload's directory decides

#### Scenario: A store that cannot be read

- **WHEN** the store is there and is locked, damaged or holds a value that is not text
- **THEN** a record that names the session and declares no scope still serves it; otherwise, when a record
  declares a scope, the turn begins with a line naming the failure and nothing is projected
