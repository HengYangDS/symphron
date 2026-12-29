# install Specification

## Purpose

One command that installs, checks and uninstalls what Symphron writes into each agent's own
configuration: the delivery hook entries that call `symphron hook <agent>`, and the reply-form
block the person supplies, without overwriting what someone else owns.

## Requirements

### Requirement: The install plans before it writes

`symphron install` with no operation SHALL report every file, entry and block that an apply would
touch, per agent, and SHALL write nothing.

#### Scenario: A plan over a machine with all three agents

- **WHEN** the command runs with no operation
- **THEN** it prints one line per agent naming the file and each change, and no file's bytes or
  modification time change

#### Scenario: An agent whose configuration is absent

- **WHEN** an agent's configuration file does not exist
- **THEN** the plan reports the agent as absent and would write no hook entry or skill for it, while a reply form it is given is still planned for that agent's block file

### Requirement: The install writes only what it owns

An apply SHALL add only entries whose command is exactly `symphron hook <agent>` and only the text
between Symphron's markers, preserve every other tool's entries and values, and write nothing into
a file it cannot read as its format or whose reply-form markers do not pair, naming that file
instead. A hook event whose value is not a list of matcher groups SHALL be reported as a fault of
its file, not raised as an unexpected error.

#### Scenario: A free location

- **WHEN** the agent's configuration holds no Symphron entry for an event
- **THEN** the apply adds one entry and preserves every other entry and value

#### Scenario: Other tools hold entries

- **WHEN** the event already holds entries of other tools
- **THEN** the apply adds Symphron's entry beside them and their entries and values stay as they
  were

#### Scenario: The configuration cannot be read

- **WHEN** a configuration file is not valid JSON or a reply-form block's markers do not pair
- **THEN** nothing in that file changes, the file is named in the report, and the other files of
  the run are still written

#### Scenario: A hook event that is not a list

- **WHEN** a configuration file is valid JSON and a hook event holds `null` or another value that
  is not a list of matcher groups
- **THEN** the plan refuses the file, the check reports its entries unreadable, the apply writes
  nothing into it and reports it refused, and none of them raises an unexpected error

### Requirement: A failed run restores what it wrote

Before its first write an apply SHALL record each touched file's bytes and hash under a numbered
run directory, and a failure part-way SHALL restore every file of the run and release the run
directory. When a file cannot be restored, the run directory and the backups it holds SHALL stay
in place, and the fault SHALL name the paths that could not be restored.

#### Scenario: A write fails part-way

- **WHEN** writing one agent's file fails after another file was written
- **THEN** every file the run touched holds its recorded bytes again and the run directory is gone

#### Scenario: A restore fails

- **WHEN** a write fails part-way and restoring one of the files it wrote fails as well
- **THEN** the fault names the path that could not be restored, and the run directory with its
  recorded bytes is still there

#### Scenario: An unexpected error part-way

- **WHEN** an apply raises an error other than a write error after another file was written
- **THEN** every file the run touched holds its recorded bytes again, the run directory is gone,
  and the fault names the error

### Requirement: The uninstall removes only what the run wrote and verifies the result

`--uninstall` SHALL remove the entries and blocks the run's manifest records, restore nothing it
did not write, and check each file's SHA-256 against the recorded before-hash; a mismatch SHALL be
reported, not forced. An error while removing or reading one item SHALL be reported for that item,
and the remaining items SHALL still be processed.

#### Scenario: A completed installation is uninstalled

- **WHEN** `--uninstall` runs against a run's manifest
- **THEN** each touched file holds its recorded before-hash again, the person's records and other
  agents' entries are unchanged, and the run directory is released

#### Scenario: The file changed after installation

- **WHEN** a touched file's hash differs from the recorded before-hash after removal
- **THEN** the command reports the mismatch with the file and both hashes and leaves the file as
  it is

#### Scenario: One item raises while uninstalling

- **WHEN** removing or checking one item raises an error, such as a file that cannot be read
- **THEN** the report names that file and the error, the run directory stays, and every other
  item is still removed and checked

### Requirement: The reply form lands as one marked block from the person's file

With `--reply-form PATH` an apply SHALL write the file's text followed by the convention generated from the conventions, separated by a blank line, as one block between Symphron's markers into each carrier that holds text blocks, and SHALL carry no copy of that text itself.

#### Scenario: A block is written

- **WHEN** the apply runs with `--reply-form` and a carrier's file exists
- **THEN** the file holds the person's reply form, then a blank line, then the generated convention between the markers, and the rest of the file is unchanged

#### Scenario: No reply-form file is named

- **WHEN** the command runs without `--reply-form`
- **THEN** no block is written, removed or read

### Requirement: The check reports the state without changing it

`--check` SHALL report, per agent, whether the entries and the block are present, whether the
`symphron` command is on `PATH`, and any run whose manifest was not released. It SHALL report every
record through the state `symphron record status` reports, printing a record's item count, expiry
and body hash unless it holds a fault, which it prints instead. It SHALL name, per event, the
entries there that are not Symphron's. It SHALL change nothing.

#### Scenario: A check after an installation

- **WHEN** `--check` runs after a completed apply
- **THEN** every agent is reported present and the command is reported at its path

#### Scenario: A check with the command missing

- **WHEN** `symphron` is not on `PATH`
- **THEN** the check reports it missing and names the fix, and still changes nothing

#### Scenario: Hook entries and no record

- **WHEN** the check runs on a machine whose agents hold Symphron's entries and whose configuration
  declares no record
- **THEN** it reports that no record is in force and names `symphron record init`

#### Scenario: A record in force

- **WHEN** the check runs on a machine whose configuration declares a record whose body it can read
- **THEN** that record's line holds its item count, its expiry and the body's current hash, and no
  empty value in place of them

#### Scenario: A record whose body cannot be read

- **WHEN** a declared record's body has gone or cannot be parsed
- **THEN** that record's line names the fault, and no item count is printed for it

#### Scenario: Another tool holds entries at the same event

- **WHEN** a lifecycle event holds an entry whose command is not `symphron hook <agent>`
- **THEN** the check names that entry, without changing or removing it

### Requirement: Hermes's hook entries are written as YAML lines the command owns

The command SHALL write Hermes's three delivery entries — `pre_llm_call`, `post_llm_call` and `on_session_end`, each
the command `symphron hook hermes` with a timeout — into the `hooks:` mapping of
`~/.hermes/config.yaml`, beside whatever entries another tool already holds there, and SHALL remove
only those entries, and the event keys its own run created, on uninstall.

#### Scenario: An entry is added beside a foreign one

- **WHEN** the apply runs and Hermes's `pre_llm_call` already holds another tool's entry
- **THEN** that entry stays as it was and Symphron's entry is added to the same list

#### Scenario: An event is absent

- **WHEN** the apply runs and `hooks:` has no `post_llm_call`
- **THEN** the event is created with Symphron's one entry inside the `hooks:` block, and every other
  line of the file is unchanged

#### Scenario: A structure the editor cannot account for

- **WHEN** the file's `hooks:` value is not a block mapping, an event's value is not a block list, a
  second `hooks:` key exists, or the block is indented with tabs
- **THEN** that file's item is refused with a line naming the file, and nothing at that file is
  written

#### Scenario: An uninstall after the file drifted

- **WHEN** the file changed after the run, so its recorded bytes cannot be restored
- **THEN** the uninstall removes only Symphron's three entries and the event keys the run created, and
  reports the file with its recorded and current hashes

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

### Requirement: The check names the records folder and, for Hermes, the process that reads it

`--check` SHALL report the records folder it resolved from `SYMPHRON_HOME` or the home default, and
SHALL print that folder. For Hermes it SHALL report that its hooks run in the Hermes gateway
process, whose own environment selects the records folder. The check SHALL name only the folder it
read and SHALL NOT claim the gateway reads the same one; it changes nothing.

#### Scenario: The records folder is named

- **WHEN** the check runs with `SYMPHRON_HOME` set to a folder
- **THEN** the report names that folder, and the printed report shows it

#### Scenario: Hermes's entries are reported with their host

- **WHEN** the check reports the Hermes agent, whether its entries are present or absent
- **THEN** the report says that the agent's hooks run in the Hermes gateway process, whose
  environment selects the records folder, and the printed report says the same

### Requirement: The reply form is compared with its source

With `--reply-form PATH` and a completed apply, `--check` SHALL compare each carrier's block with the person's reply form followed by the convention generated from the conventions, and with `--output-style PATH` SHALL compare that file with the same text. A difference or an absent block SHALL be reported with the file and both hashes. A carrier the check cannot read SHALL be reported as not verified, naming the file to compare by hand.

#### Scenario: A block that matches its source

- **WHEN** the check runs after an apply with `--reply-form` and the block is unchanged
- **THEN** each carrier holding the block is reported as matching

#### Scenario: The source changed after the apply

- **WHEN** the reply-form file's text differs from the text the block was written from
- **THEN** the check reports the carrier and both hashes, and changes neither file

#### Scenario: A block that lacks the convention

- **WHEN** a carrier's block holds only the person's reply form and not the generated convention
- **THEN** the check reports the carrier as different from its source

#### Scenario: An output style named

- **WHEN** `--check --output-style PATH` runs and the file holds the person's reply form followed by the generated convention
- **THEN** it is reported as matching, and a difference is reported the same way

#### Scenario: A carrier that cannot be verified

- **WHEN** no output style is named and Claude Code's carrier is the person's own output style
- **THEN** the check reports it as not verified and names the file to compare by hand

### Requirement: The check names another tool's entry without printing a value

`--check` SHALL name another tool's entry by the program it runs, read with the shell's quoting
rules, and SHALL never print a value from its command; an entry that names no program SHALL be
named by the variable name before `=` of its first word when that is a name, or by `a command`.

#### Scenario: Another tool's entry sets a variable before its command

- **WHEN** another tool's entry begins with `NAME=value` and no program in the line can be named,
  or the value holds a secret
- **THEN** the check names the entry by `NAME`, and prints neither the value nor any other part
  of the line as the name

#### Scenario: Another tool's entry quotes a path with spaces

- **WHEN** another tool's entry runs a quoted program path whose directory holds a space
- **THEN** the check names the entry by the program's last path segment

### Requirement: The convention for agents is generated from the conventions

Symphron SHALL generate the convention for agents from `conventions.toml`: the restatement phrases, the marker forms an agent writes in a question, and the answers that confirm, reject, skip or approve a reading. `symphron convention` SHALL print that text and change nothing.

#### Scenario: The printed convention

- **WHEN** `symphron convention` runs
- **THEN** it prints the generated convention, holding every restatement phrase, marker form and answer list the conventions data gives, and no file changes

#### Scenario: A value in the conventions data changes

- **WHEN** a restatement phrase, marker form or answer list in the conventions data changes
- **THEN** the printed convention and the block an apply writes show the changed value, with no other edit

### Requirement: The check lists the chats that no record serves

`symphron install --check` SHALL list each private Hermes chat without a directory that holds typed
messages and that no record in force names, as `<source>:<chat id>` with the count of its messages. It
SHALL read the store only.

#### Scenario: A chat that no record names

- **WHEN** the store holds such a chat
- **THEN** the check names it, its count and the setting that serves it

#### Scenario: A chat without its person's id

- **WHEN** the store states for such a chat another user id than the chat's, or none, as for a chat that Hermes
  opened itself
- **THEN** the check names it and says that no record can serve it, whether one names it or not

#### Scenario: A store that cannot be read

- **WHEN** the store is there and is locked or damaged
- **THEN** the check names the failure; without a store or its columns it says nothing of chats

### Requirement: The check says where an entry is trusted in Codex

When a Codex entry is not trusted, the step the check names SHALL say to start Codex in a folder that it
already trusts.

#### Scenario: An untrusted entry

- **WHEN** Codex lists one of Symphron's entries as not trusted
- **THEN** the step names a folder that Codex already trusts, and `/hooks`

### Requirement: The install ships the two skills with the command

`symphron install` SHALL write the two skills, `symphron-record` and `symphron-closeout`, for each
agent whose configuration exists, as `<name>/SKILL.md` under that agent's skills folder
(`.claude/skills`, `.codex/skills`, `.hermes/skills` in the person's home), holding the exact text
of the running command's package, and SHALL write nothing for an absent agent.

#### Scenario: A plan over a machine with two agents

- **WHEN** the command runs with no operation and two agents' configurations exist
- **THEN** the plan reports each of the two agents' skills as `would write` and the absent agent's
  as none, and writes nothing

#### Scenario: An apply writes the packaged text

- **WHEN** the command runs with `--apply`
- **THEN** each present agent's skills folder holds both `SKILL.md` files, each equal to the
  package's text, and the run records them

### Requirement: A changed skill is replaced and restored

An installed skill whose text differs from the package's SHALL be reported and replaced on apply
with the run's backup; the uninstall SHALL restore the bytes that were there before, or remove
the file and its skill folder when the run created them and nothing else is in the folder.

#### Scenario: A skill from another version

- **WHEN** an installed skill's text differs from the package's
- **THEN** the plan reports `would replace`, the apply replaces it keeping a backup, and the
  uninstall restores the earlier text

#### Scenario: An uninstall removes what it created

- **WHEN** the run created the skill folder and the uninstall runs
- **THEN** the skill files and the empty skill folders are removed and the run is released

#### Scenario: A skill the person edited after the installation

- **WHEN** a skill the run created holds other text at the uninstall
- **THEN** the uninstall reports it `mismatch` and keeps the file

### Requirement: The check compares each installed skill with the command

`symphron install --check` SHALL report, for each present agent and each skill, `matching` when
the installed text equals the package's, `different` when it does not, `absent` when the file
is missing, and `unreadable` when the file cannot be read, naming the file, and SHALL report an
installation whose skills are not all matching as waiting.

#### Scenario: A check after an installation

- **WHEN** the command runs with `--check` after an apply
- **THEN** each present agent's two skills are reported `matching` with their files named

#### Scenario: A skill edited after the installation

- **WHEN** an installed skill's text differs from the package's
- **THEN** the check reports it `different` with its file named and the installation as waiting

### Requirement: An event holds Symphron's entry as declared

An event SHALL be reported as holding its entry only when it holds exactly one entry whose command
is `symphron hook <agent>` and that entry is the declared one. Any other number of entries with that
command SHALL be reported as stale, and an apply SHALL leave exactly one of them, the declared one,
with every other tool's entry unchanged.

#### Scenario: A second Symphron entry at an event

- **WHEN** an event holds the declared Symphron entry and a second entry whose command is
  `symphron hook <agent>`, under another matcher or with another timeout
- **THEN** the plan and the check report that event as stale, and the apply leaves exactly one
  Symphron entry there, the declared one, with every other tool's entries unchanged
