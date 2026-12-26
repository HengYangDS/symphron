---
subject: docs:en:guide
role: how-to
state: canonical
relations:
  part_of: docs:en
---

# Keep your instructions in force across coding agents

Symphron keeps what you told your coding agents in front of them: through long sessions, after compaction, and when you move to another agent. It stores your words verbatim, lets an agent write down how it reads them, and records whether you confirmed that reading. It works with Claude Code, Codex and Hermes.

## The problem

Three things lose instructions in agent work:

- **Compaction.** When a session's context fills, the agent replaces older turns with a summary. An instruction given in passing early on survives only if the summary kept it.
- **Switching agents.** A new session, or another agent, starts from its own instruction files. What you said in the last session is not among them.
- **Unchecked readings.** A short instruction such as "don't break the API" has to be interpreted. The agent forms a reading and acts on it, and nobody checks that reading with you.

The evidence that matters is in your own sessions: how often you repeat something you already said, and how often an agent acted on a reading you would not have agreed to. [Measure the effect](#measure-the-effect) shows how to count both.

## Before and after

|                                             | Without Symphron                                  | With Symphron                                                                                                                         |
| ------------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| An instruction from early in a long session | Survives compaction only if the summary kept it   | Delivered verbatim when a session starts, and again after compaction or resume                                                        |
| Moving to another agent                     | It starts from its own instruction files          | A session in the same scope receives the same projection                                                                              |
| The agent's reading of a short instruction  | Formed and acted on silently                      | Written into the record and shown as unconfirmed until you confirm it                                                                 |
| A reading you correct                       | The old reading stays in the conversation history | The next prompt replaces it in every session that holds it; only your words are shown until the agent writes a new reading            |
| Your words                                  | Paraphrased in summaries                          | Stored once, verbatim, in an append-only ledger; text that gitleaks reports as a secret, such as a key or a password, is masked first |

## Install

You need [uv](https://docs.astral.sh/uv/), [gitleaks](https://github.com/gitleaks/gitleaks) (without it Symphron stores nothing; the minimum version is under `[redaction]` in [`conventions.toml`](../../src/symphron/conventions.toml)), and at least one of Claude Code, Codex or Hermes. Symphron supports macOS (Apple silicon) and Linux (x64 and arm64); other platforms, including Windows, are not supported.

1. Install the command from a release tag. The tags, and what each release holds, are listed in [`CHANGELOG.md`](../../CHANGELOG.md).
   ```bash
   uv tool install "git+https://github.com/HengYangDS/symphron@<tag>"
   ```

   uv chooses a Python that satisfies the project's `requires-python`. Once it is installed, `symphron --version` prints the version of the release you installed: the tag without its leading `v`.

2. See what would be written, then write it.
   ```bash
   symphron install                              # the plan: every file and entry, per agent; writes nothing
   symphron install --apply --reply-form <file>  # write the hook entries, and your reply form with Symphron's convention as one marked block
   symphron install --check                      # report the state; changes nothing
   symphron convention                           # print the convention Symphron gives your agents
   ```

   `--reply-form` is optional. The file stays yours and Symphron keeps no copy of it; the plan names where its block lands. The block holds your reply form followed by the convention Symphron generates from `conventions.toml`. Symphron writes no block for Claude Code: its carrier is your own output style, which `--check` reports and does not write. Put the reply form and, after one blank line, the output of `symphron convention` in your output style, or in your `CLAUDE.md`.

   An apply also writes the two skills Symphron ships, `symphron-record` and `symphron-closeout`, into each agent's skills folder (`.claude/skills`, `.codex/skills` or `.hermes/skills` in your home), each as its own folder holding one `SKILL.md`. Their text is the running command's own, so `--check` compares each installed copy with it and reports a copy from another version as different; the uninstall removes what the run wrote, as it does for the hooks. Symphron's installer owns these two folders: no skill manager or other tool deploys, duplicates or edits them, and a later apply replaces them with the running command's text.

3. Do what `--check` names for each agent. Codex runs a new or changed hook only after you trust it in Codex, and Hermes only after you approve it (unless it accepts hooks automatically). Symphron grants neither.

## Write your record

A record is an items ledger, a body Symphron generates from it, and a few lines of configuration. The ledger keeps each item by version, one instruction per item, with its level, state, fields and latest reading. The body is a generated Markdown view of the ledger:

```markdown
<!-- Generated by symphron from the items ledger; change items with `symphron item add|change|read|state|withdraw|split`, not this file. -->

### C-1 · constraint · active

- Words: 「Until 2.0, don't break the public API.」
- Reading: Until 2.0 ships, no response field is removed, renamed or changes type; new fields may be added.
- Relations: limits T-1.
- Held by: none (a standing rule)
```

- The heading is `### <ID> · <level> · <state>`. The levels and states the grammar accepts, and the states that are delivered, are listed under `[body]` in `conventions.toml`.
- `Words` holds your words verbatim, each quote between 「 and 」. A quote counts as yours only when it is found, character for character, in a message Symphron stored from you; otherwise it is shown as unverified.
- `Reading` is the agent's interpretation, kept as versions in `readings.jsonl`. `Relations` may say `serves G-1` or `limited by C-1`.
- `Applies to` lists the directories or files the item applies to, separated by commas. A relative path resolves against the record's repository root (the nearest ancestor of the body holding `.git`, or the body's directory when there is none); without the line the item applies everywhere.

Change items with the item commands:

```text
symphron item add --record NAME --id ID --level LEVEL [--state STATE] [--reading TEXT] [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] [--agent AGENT --session ID] [--json]
symphron item change --record NAME --id ID [--level LEVEL] [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] [--agent AGENT --session ID] [--json]
symphron item read --record NAME --id ID --text TEXT [--agent AGENT --session ID] [--json]
symphron item state --record NAME --id ID --state STATE [--agent AGENT --session ID] [--json]
symphron item withdraw --record NAME --id ID [--agent AGENT --session ID] [--json]
symphron item split --record NAME --id ID --into ID [--into ID]... [--agent AGENT --session ID] [--json]
symphron item list --record NAME [--json]
symphron item show --record NAME --id ID [--json]
symphron entry withdraw --record NAME --ledger words|questions --message ID [--agent AGENT --session ID] [--json]
```

Each command holds the ledger folder's lock, validates the whole change before writing, appends one version of the item (or, for `item read`, the next version of the reading in `readings.jsonl`), and rewrites the body from the ledger. Earlier versions stay. With both `--agent` and `--session` the writer is the agent and session; with neither it is the person; with only one the command refuses. `item add` and `item change` refuse a result that lacks a field its level requires. Do not edit the body by hand: before appending, each item command compares the body with the text the ledger generates and, when they differ, stops naming the first differing lines and writes nothing. `symphron record render --record NAME` writes the generated body again from the ledger; a hand edit it replaces is first kept beside the ledgers as `body.replaced-<hash>.md`, and the command prints the path.

A stored words or question entry cannot be removed from its ledger. `symphron entry withdraw` appends a withdrawal to `withdrawals.jsonl`, naming the ledger and the message id. From then on every reader ignores that message's rows in that ledger: the agreement state, quote evidence, the projection, destination listing and `destination set`. The rows stay in their ledger unchanged, and a message extracted again stays withdrawn. A message the named ledger does not hold, and one already withdrawn, are refused.

`--applies PATTERN`, repeated, sets where an item applies; `--everywhere` clears it. A pattern cannot be empty, hold a comma or a line break, or start with `~`; it is stored with `.` and `..` resolved, its trailing slash dropped, and symbolic links and letter case resolved. `Applies to` cannot be given as `--field`. A split child inherits its parent's patterns, and an import reads `Applies to` back into them. `symphron item list --record NAME` prints one line per item: its id, level, state and where it applies (`everywhere`, or the patterns joined by `, `).

Declare the record with `symphron record init`. It imports an existing Markdown body once: saves the original bytes read-only as `body.before-items.md` beside the ledgers, appends version 1 of each item and each reading, writes the generated body, records its hash and writes the configuration. With `--new` and a path that does not exist yet, it creates an empty ledger and a body holding only the generated header. It prints what it made:

```bash
symphron record init --body /absolute/path/to/record.md --scope /absolute/path/to/work --until 2031-06-30
```

`symphron record import --record NAME` makes the same import for a record declared before the items ledger existed. It refuses a record whose ledger or saved original already exists, and a body the grammar refuses.

A record is in force in the directories its `scope` names, and a session is served when its working directory lies inside one. `--scope` may be given more than once. Two records never overlap: `record init` refuses a scope that holds, or is held by, another record's scope, naming both. `--name` defaults to the body's file name.

Session ids narrow a record rather than scope it. `record status` and `install --check` print each record's scope and the sessions it narrows to; a record that names sessions and no scope serves exactly those sessions, as a file written before scopes existed does. To find a session's id: for Claude Code it is the name of the transcript file under `~/.claude/projects/<project folder>/`, without `.jsonl`; for Codex it is the id at the end of `rollout-<time>-<id>.jsonl` under `~/.codex/sessions/<year>/<month>/<day>/`; `hermes sessions list` shows Hermes's.

`record init` declares sessions too: `--session ID` and `--conversation ID`, each repeatable, name what the record serves, and a record needs a scope, a session or a conversation. Claude Code's desktop app continues a conversation under a new session id after some stops, and it states the conversation's own id to the hooks in `CLAUDE_CODE_HOST_SESSION_ID`; a record that lists that id under `--conversation` keeps serving the conversation across its session ids. An agent in the conversation can print it with `echo $CLAUDE_CODE_HOST_SESSION_ID`. List the session ids the conversation has run under with `--session` as well, so that their words reach the ledgers. `record init` refuses a session or conversation that another record in force already serves. When two records would serve one session, the one that names it does. Where it gives the session's id, and not its conversation's alone, the other also stops reading that session, even if it had read it before. `--budget CHARS` sets how many characters the projection keeps within. Claude Code shows the model only a short preview of a hook text over 10,000 characters, so the hook there keeps the projection within that limit even when the budget is larger. Questions are never cut; when they alone exceed the limit, the header says that the projection is over budget.

`symphron record status` reports each record: its body's path and its declared and current hashes, its items by state read from the items ledger, the time of its last ledger update and of its last delivery, in this host's local time with the UTC offset, and whether it is still in force or has expired. A body edited outside the product shows two different hashes and a line naming the first changed line; a record without an items ledger is reported with the command that imports it. Restatements whose text fits the latest reading of two or more items are listed under `unresolved restatements`, each with its message, its text and the items it fits; `none` means there are none. `body defects` counts the items in force that state no value for a field their level requires, or whose Plan names no `.md` file or does not name the item; each is listed on its own line, and `none` means the record is whole. `install --check` reports the same state, and names, at each lifecycle event, the entries that are some other tool's, so a second projector is visible without being changed.

Hermes runs its hooks in its gateway process. The directory of a conversation is therefore the one Hermes's own store states for it, and a conversation without one, as on a messaging channel or after `/new` in the terminal, is served only by a record that names its session and declares no scope, or that names its chat; otherwise its first turn says so. To take in a private chat of yours, add `chats = ["<source>:<chat id>"]` to the record in `config.toml`, for example `chats = ["weixin:peer-1"]`; `symphron install --check` lists the chats that no record serves in this form. WeChat (`weixin`) and WeCom (`wecom`) chats can be named. The agent there is shown only the items that apply everywhere, and what you type is stored, also what you typed before in the session that is in use. Whoever else writes to the same bot has a chat of their own, and a group is never served. If you set `SYMPHRON_HOME`, set it where the gateway starts; `--check` prints the folder it read, which is not necessarily the gateway's.

The ledgers (the items and their versions, your stored words, the questions Claude Code agents showed you, the versions of each reading and a log of deliveries) are kept under `records/<name>/` in the folder that holds the configuration, and what each session was told under `held/` in the same folder: `~/.config/symphron/` unless `SYMPHRON_HOME` names another folder. The projection is built from the items ledger and the readings ledger; a missing or deleted body does not stop it.

## What commands print

A command that reports a result prints a frame for a person at a terminal, and with `--json` one JSON document for a script. Both come from the same result and carry the same facts and exit status. The first line of a frame names the command and its state: `ok` (it did what was asked), `waiting` (the result waits on you) or `refused` (it did not). Labelled fields follow, aligned in one column, and a `next` field names the command to run next. A refusal states its problem as a title line, then `evidence`, `impact` and `fix`:

```text
symphron item change: ok
item  C-1 v2 change (active)
```

```text
symphron item change: refused
nothing to change; give --level, --field, --applies or --everywhere
impact  no item was changed
fix     fix the fault named above, then run the command again
```

With `--json`, standard output holds that one JSON object and nothing else: `schema_version`, `ok`, `state`, `command`, then the command's own keys, or a `problem` object with `title`, `evidence`, `impact` and `fix`. `state` is `ok`, `waiting` or `refused`, and `ok` is true unless `state` is `refused`. A script reads this document; the frame's layout is for people and changes with the terminal width.

```json
{
  "schema_version": 1,
  "ok": true,
  "state": "ok",
  "command": "symphron item list",
  "items": [
    {
      "id": "C-1",
      "level": "constraint",
      "state": "active",
      "applies": null
    }
  ]
}
```

On a terminal, a frame's values wrap to the terminal width and its state is coloured; in a pipe it is plain text, unwrapped and uncut. `--version` and `convention` keep their text output, and with `--json` add a document carrying `version` or `text`. Diagnostics that are not a result go to standard error: readable on a terminal, one JSON object per line in a pipe, with `LOG_FORMAT=human` or `LOG_FORMAT=json` choosing the form.

## Daily use

On the first prompt of a session, and after a resume, a clear, a compaction or a fork, the agent receives the projection: one line for each item, grouped by level, with your words between `「` and `」` and the agent's reading after `→`. Words not found among your stored messages are marked `unverified`; a reading that waits for your answer or that you confirmed says so, and so does an item that was put off. An item also names the goal it serves and the items that limit it, when they are shown. The projection selects the items that apply everywhere, whose patterns cover the session's current directory, or whose patterns meet a path named in the prompt (a token holding `/`, with a trailing `:line` or `:line:column` removed, a relative one resolved against the session's directory; a directory above the session's names no place); the header counts those that apply elsewhere and points to `symphron item list --record NAME`, and the budget applies to the selected items only. Over the budget it first gives up readings, but not of words too short to tell what they mean, and then items: decisions first, then goals, tasks and constraints, the older before the newer; questions are never cut. `symphron item show --record NAME --id ID` prints one item in full, with the times of its words, how its reading stands and which words were not found. A later prompt adds only what is new for that session: a ledger update that failed, did not finish or never ran, its own messages without a destination that it was not told of yet, and the items that are new to it, that changed, or that are no longer in force; with nothing new it adds nothing. If you take a conversation back to an earlier point in the same session, the agent loses what was sent after it and Symphron is not told; resume the session to have the projection sent again. Hermes keeps no hook text from one turn to the next, so there the agent receives the projection on every turn. At the end of each turn, also of one that failed or that you interrupted, Symphron stores your new words (a Codex turn that ends in an error is stored with the next one); for Claude Code it also stores the questions the agent showed you in the question log. A Codex or Hermes session has no question log, so only your words are stored there. It reads each session record from where it stopped the turn before, so a turn's end costs what is new, and then the other session records the record names. A record too large to read within one turn's limit is read over several turns; until then the agent is told how many bytes are still to be read, and of any session the record lists whose record was not found.

Symphron generates the convention it gives your agents from [`conventions.toml`](../../src/symphron/conventions.toml): how an agent restates a reading, how it names an item and version in the question control, which answers confirm, reject or skip a reading, how it asks for approval, and the habits that make the record useful. `symphron install --apply --reply-form <file>` writes it into the reply-form block after your reply form, and `symphron convention` prints it, for Claude Code's output style.

Symphron binds a restatement by its text: when the text is the latest reading of exactly one item, the restatement is about that item; when two items have the same latest reading, it binds neither and `record status` lists the restatement as unresolved. A marker in an older restatement keeps the binding it gave.

Confirmation works only in Claude Code, whose session record holds the questions and restatements the agent showed you; in Codex and Hermes your answer is stored as your words but confirms no reading: a reading not confirmed in Claude Code stays "not contradicted", and one confirmed there keeps its confirmation. In Claude Code you confirm a reading by choosing a confirming option in the agent's question control, or, when the agent has restated one item, by sending a next message that is one of the confirming phrases. The phrases that count are in the convention Symphron prints. Answering the control with anything else corrects the reading (rejecting voids it; skipping leaves it as it was); a typed rejecting phrase after one restatement does not void the reading and leaves it awaiting an answer rather than not contradicted. The agent then rewrites it, and the new version goes through the same steps.

A reading shown long ago and never answered is shown as "not contradicted", never as confirmed. Confirming a reading does not approve a hard-to-undo action it allows; that needs its own approval question.

## Destinations

Each message you type yourself needs a destination in the items ledger: an item id the ledger holds,
or none with a reason code from the `[destinations]` table in `conventions.toml`
(`acknowledgement`, `question`, `answer`). A destination is an entry in `destinations.jsonl`
beside the ledgers, naming the message by its id and text hash, the destination, who wrote it (the
rule and its version, or an agent and its session) and the UTC time; the latest entry for a
message is in force and earlier ones stay. Control answers, relayed words and pending-origin words
need none.

At the end of each turn, after storing your words, the hook applies the acknowledgement rule to
every own typed message without a destination: when the text with all whitespace and punctuation
removed and case folded is in the list under `[destinations]` within the length limit, the rule
records a destination of none with reason `acknowledgement`. The hook also writes
`destinations.json` beside the ledgers the first time, holding the number of words already stored,
so messages stored before that are older backlog.

A `## No destination yet` section before the projection lists the messages typed in the same session
since the mark that still have no destination, newest last up to the list limit, with the command that
sets one. Older messages and those of other sessions are only counted, so this section quotes nothing
typed in another session. Each message is listed once until the next projection; when the budget has no
room for the section, the next prompt brings it, except in Hermes, where it waits for a projection with
room.

The agent gives the remaining messages a destination with:

```text
symphron destination set --record NAME --message ID (--item ITEM | --none REASON) --agent AGENT --session ID [--json]
```

`symphron destination list [--record NAME] [--limit N]` applies the acknowledgement rule and prints
the own typed messages that still have no destination, oldest first; without `--record` it reads
every record. `symphron record status` reports for each record how many own typed messages have a
destination, how many have none, and how many the rule decided.

## Measure the effect

Count for a week without Symphron and a week with it:

- how often you restate an instruction you gave earlier;
- how often an agent acted on a reading that you then corrected.

Symphron's own records show the rest. `deliveries.jsonl` in the ledgers folder has one line per delivery, with its size and what was shortened or cut, and the projection marks the readings that wait for your answer. These are signals from your own use, not a controlled comparison.

## Uninstall

```bash
symphron install --uninstall  # removes only what the run wrote, and checks each file against its recorded hash
uv tool uninstall symphron
```

Your record body, configuration and ledgers stay. To remove them, delete the folder that holds the configuration and ledgers, and the body file if it lives elsewhere.

## Teams

Each member installs from the same release tag, and reviews and trusts the hooks in their own agents. Teams with an administrator can also deliver plugins and trusted hooks centrally (Claude's organization plugin marketplace and managed settings, Codex's `requirements.toml`); Symphron does not provide that path yet. A record holds one person's words and authorizations: share the method, not the record.

## A worked case

[`case.md`](case.md) follows one instruction from the words to an agent acting on it, through a correction, a compaction and a switch to another agent.
