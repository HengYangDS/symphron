## Context

Read on this host on 2026-12-09, on codex-cli 0.174.0 and Hermes Agent 1.0.0:

- Codex's app-server answers `hooks/list` after `initialize` and `initialized`. Each listed hook
  carries `eventName` (camel case, such as `userPromptSubmit`), `sourcePath`, `command`, `enabled`
  and `trustStatus`, which is one of `managed`, `trusted`, `modified` and `untrusted`. Codex runs a
  user hook only when it is trusted. Trust is persisted by Codex's own review screen, which Codex
  shows at start when hooks are new or changed, and by its `/hooks` command. The app-server offers
  no method that grants trust.
- Hermes registers a configured shell hook only when its exact `(event, command)` pair is in
  `shell-hooks-allowlist.json` in its home, or when an opt-in is in force. The opt-ins are the
  configuration key `hooks_auto_accept`, the variable `HERMES_ACCEPT_HOOKS` and the process's own
  `--accept-hooks`. Hermes asks the person at a terminal when `hermes` or `hermes chat` starts.
  A missing allowlist means nothing is approved; a file that is not JSON, not an object, or whose
  `approvals` is not a list cannot be trusted.
- On this host, Codex listed Symphron's three entries as `untrusted` or `modified`, and the
  allowlist held one approval, which was not Symphron's. The check reported all five as present.
- Surveyed on 2026-12-09 with `tool-survey`: no deployed Skill, Skills-library or market package,
  agent-native CLI or installed tool reads Codex's hook trust or Hermes's hook consent.
  `hermes hooks list` prints consent for a person to read, not for a program.

## Goals / Non-Goals

**Goals**

- For every Codex and Hermes entry that is present, the check says whether the agent will run it.
- Each answer comes from the agent's own record of consent, read the way the agent reads it.
- A state that cannot be read is reported with its reason, and the rest of the check still runs.

**Non-Goals**

- Granting trust or approval. The person consents in the agent's own interface; the check names
  where.
- Reading consent that exists only in a running process: `--accept-hooks`, `HERMES_ACCEPT_HOOKS`,
  `HERMES_SAFE_MODE` and Codex's `--dangerously-bypass-hook-trust` belong to the process that was
  started with them.
- A check for Claude Code. Its user-settings hooks need no trust. A reader for a setting that
  turns them off, such as `disableAllHooks`, would join `trust.py` beside the other two; none is
  built here.

## Decisions

1. **Codex is asked; its rule is not copied.** Codex binds trust to a hash of the entry and its
   position, so a local recomputation would copy an internal rule that can change without notice.
   The check starts `codex app-server` with `CODEX_HOME` set to the `.codex` directory the install
   writes, sends `initialize`, `initialized` and `hooks/list`, and lists the hooks for a new empty
   temporary directory, so that no project layer applies.
2. **One exchange, one deadline, one process group.** The whole exchange is bounded by 20 seconds.
   The process runs in its own session. On every path its group is sent SIGTERM, given up to two
   seconds to close the pipe, then sent SIGKILL, and only then is the leader reaped, so the group
   id cannot be reused and a child that ignores SIGTERM or holds the pipe does not outlive the
   check. A process that cannot start, exits early, refuses a request or stays silent past the
   deadline leaves each present entry reported as `unread: <reason>`.
3. **An entry is Symphron's by command, file and event.** A listed hook is Symphron's when its
   command is exactly `symphron hook codex`, its `sourcePath` resolves to the hooks file the install
   writes, and its `eventName` is the file's event name with the first letter in lower case. Its
   state is the trust status, or `disabled` when Codex lists it disabled. An event Codex does not
   list is `not listed`; several listed entries for one event show their distinct states joined by
   `/`. An unknown status is shown in quotes, so no part of it can equal a state that waits on the
   person and name a wrong step. Paths are compared after `realpath`, which does not fold letter
   case; Codex reports the path built from the `CODEX_HOME` the check passes, so both spellings
   come from the same string.
4. **A reply of unknown shape is not guessed at.** A reply without a `data` list, an entry without a
   `hooks` list, or a hook whose `eventName`, `sourcePath`, `trustStatus` or `enabled` has another
   type, or whose `sourcePath` is not absolute, makes the whole reply unread. A trust status outside
   the four known values is unread for that entry. Only a message whose `id` is the request's own
   integer answers it; notifications, server requests and blank lines are skipped.
5. **Hermes's consent rule is read the way Hermes reads it.** The allowlist is read as UTF-8 with an
   optional byte-order mark from the `.hermes` directory the install writes. An exact pair is
   `approved`; otherwise `hooks_auto_accept` decides `auto-accept`; otherwise an allowlist that
   cannot be trusted is `unread`, and a readable one is `not approved`. The key is read only on its
   own top-level line, bare or in matching quotes, with a blank after its colon. Its value is read
   as YAML 1.1 reads one word or one quoted string: an unquoted `true`, `yes` or `on` in any case is
   accepted, a quoted value is accepted when its trimmed text is one of `1`, `true`, `yes` and
   `on`, and any other word is not. A second key, a line that names the key without being one, a
   value on further lines, or any other value is unread. A configuration that starts with a
   byte-order mark is refused as a whole, by the same line reader the install uses.
6. **The report adds to the entries; it does not change them.** Each Codex and Hermes agent gains a
   `trust` mapping for its present entries and, when an entry waits on the person, a `trust_fix`
   naming the step. The text output shows the state after each entry and the step as a `fix:` line.
7. **The executable comes from the boundary.** `check` takes the Codex executable as an argument;
   the command line resolves `codex` on `PATH`. Tests pass a fake executable and never reach the
   real one.

## Risks / Trade-offs

- **An experimental interface.** `hooks/list` is part of the app-server's experimental API. If a
  later Codex renames the method or changes the fields, the check reports the entries unread with
  the reason rather than a wrong state.
- **Codex runs while the check reads.** Starting the app-server takes time (the whole check took
  1.7 seconds on this host on 2026-12-09), and Codex may write its own logs and state in its home
  while it answers. Symphron writes nothing but an empty temporary
  directory, which it removes.
- **A copied consent rule can drift.** If Hermes changes how it reads the allowlist or the opt-in,
  the check can disagree with Hermes. The rule is narrow and named here, so a change is found by
  reading one function.
