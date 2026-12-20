## ADDED Requirements

### Requirement: The hooks give the projection the session's directory and the prompt's text

On each delivery the Claude Code, Codex and Hermes hooks SHALL pass the session's current
directory and, when the event carries a prompt, its text into the projection. Claude Code and
Codex SHALL pass the payload's `cwd`, and its `prompt` on `UserPromptSubmit`; a session start that
resumes, compacts or forks SHALL pass `cwd` and no prompt. Hermes SHALL pass the payload's `cwd`
and `extra.user_message` of `pre_llm_call`. A value that is not text SHALL be passed as none.

#### Scenario: A Claude Code prompt

- **WHEN** a Claude Code prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Claude Code resumed session

- **WHEN** a Claude Code session starts with `resume`, `compact` or `fork`
- **THEN** the projection selects by the payload's directory and no prompt text

#### Scenario: A Codex prompt

- **WHEN** a Codex prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Hermes turn

- **WHEN** Hermes `pre_llm_call` carries a directory and `extra.user_message`
- **THEN** the projection selects the items that apply to that directory or to the paths the message names
