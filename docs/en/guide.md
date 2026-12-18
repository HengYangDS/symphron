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
| An instruction from early in a long session | Survives compaction only if the summary kept it   | Delivered verbatim on every prompt, and again after compaction or resume                                                              |
| Moving to another agent                     | It starts from its own instruction files          | A session in the same scope receives the same projection                                                                              |
| The agent's reading of a short instruction  | Formed and acted on silently                      | Written into the record and shown as "to confirm" until you confirm it                                                                |
| A reading you correct                       | The old reading stays in the conversation history | The corrected version leaves the projection; only your words are shown until the agent writes a new reading                           |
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
   symphron install --apply --reply-form <file>  # write the hook entries, and your reply form as one marked block
   symphron install --check                      # report the state; changes nothing
   ```

   `--reply-form` is optional. The file stays yours and Symphron keeps no copy of it; the plan names where its block lands. Symphron writes no block for Claude Code: its carrier is your own output style, which `--check` reports and does not write. Put the reply form and the [convention below](#daily-use) in your output style, or in your `CLAUDE.md`.

3. Do what `--check` names for each agent. Codex runs a new or changed hook only after you trust it in Codex, and Hermes only after you approve it (unless it accepts hooks automatically). Symphron grants neither.

## Write your record

A record is a Markdown file you own, the body, plus a few lines of configuration. The body holds one item per instruction:

```markdown
### C-1 · constraint · active

- Words: 「Until 2.0, don't break the public API.」
- Reading (inference, likely): Until 2.0 ships, no response field is removed, renamed or changes type; new fields may be added.
- Relations: limits T-1.
```

- The heading is `### <ID> · <level> · <state>`. The levels and states the grammar accepts, and the states that are delivered, are listed under `[body]` in `conventions.toml`.
- `Words` holds your words verbatim, each quote between 「 and 」. A quote counts as yours only when it is found, character for character, in a message Symphron stored from you; otherwise it is shown as unverified.
- `Reading` is the agent's interpretation, marked as inference. `Relations` may say `serves G-1` or `limited by C-1`.

Declare the record with `symphron record init`. It writes the configuration, creates the ledgers folder and prints what it made; your body is read and never moved, copied or edited:

```bash
symphron record init --body /absolute/path/to/record.md --scope /absolute/path/to/work --until 2031-06-30
```

A record is in force in the directories its `scope` names, and a session is served when its working directory lies inside one. `--scope` may be given more than once. Two records never overlap: `record init` refuses a scope that holds, or is held by, another record's scope, naming both. `--name` defaults to the body's file name.

Session ids narrow a record rather than scope it. `record status` and `install --check` print each record's scope and the sessions it narrows to; a record that names sessions and no scope serves exactly those sessions, as a file written before scopes existed does. To find a session's id: for Claude Code it is the name of the transcript file under `~/.claude/projects/<project folder>/`, without `.jsonl`; for Codex it is the id at the end of `rollout-<time>-<id>.jsonl` under `~/.codex/sessions/<year>/<month>/<day>/`; `hermes sessions list` shows Hermes's.

`record init` declares sessions too: `--session ID` and `--conversation ID`, each repeatable, name what the record serves, and a record needs a scope, a session or a conversation. Claude Code's desktop app continues a conversation under a new session id after some stops, and it states the conversation's own id to the hooks in `CLAUDE_CODE_HOST_SESSION_ID`; a record that lists that id under `--conversation` keeps serving the conversation across its session ids. An agent in the conversation can print it with `echo $CLAUDE_CODE_HOST_SESSION_ID`. List the session ids the conversation has run under with `--session` as well, so that their words reach the ledgers. `record init` refuses a session or conversation that another record in force already serves. `--budget CHARS` sets how many characters the projection keeps within.

`symphron record status` reports each record: its body and the body's hash now against the hash it was adopted with, its items by state, the time of its last ledger update and of its last delivery, in this host's local time with the UTC offset, and whether it is still in force or has expired. A body edited outside the product shows two different hashes. `body defects` counts the items in force that state no value for a field their level requires, or whose Plan names no `.md` file or does not name the item; each is listed on its own line, and `none` means the record is whole. `install --check` reports the same state, and names, at each lifecycle event, the entries that are some other tool's, so a second projector is visible without being changed.

Hermes runs its hooks in its gateway process, so if you set `SYMPHRON_HOME`, set it where the gateway starts; `--check` prints the folder it read, which is not necessarily the gateway's.

The ledgers (your stored words, the questions Claude Code agents showed you, the versions of each reading and a log of deliveries) are kept under `records/<name>/` in the folder that holds the configuration: `~/.config/symphron/` unless `SYMPHRON_HOME` names another folder.

## Daily use

On every prompt, and after compaction or resume, the agent receives the projection: your verified words and confirmed readings under "Basis", everything else under "To confirm" with its state. At the end of each turn Symphron stores your new words; for Claude Code it also stores the questions the agent showed you in the question log. A Codex or Hermes session has no question log, so only your words are stored there. It reads each session record from where it stopped the turn before, so a turn's end costs what is new, and then the other session records the record names. A record too large to read within one turn's limit is read over several turns; until then the projection's first line says how many bytes are still to be read, and names any session the record lists whose record was not found.

Give your agents this convention, in your reply form or instruction file:

```text
When you restate how you read an item of my record, restate one item per message:
I read this as: [<ID> v<N>] <the reading, exactly as written in the record body>
<N> is the reading's latest version in readings.jsonl in the record's ledgers folder.
My confirming a reading never approves an action.
```

Confirmation works only in Claude Code, whose session record holds the questions and restatements the agent showed you; in Codex and Hermes your answer is stored as your words but confirms no reading: a reading not confirmed in Claude Code stays "not contradicted", and one confirmed there keeps its confirmation. In Claude Code you confirm a reading by choosing a confirming option in the agent's question control, or, when the agent has restated one item, by starting your next message with a confirming phrase such as "Yes" followed by punctuation, a space or nothing. Answering the control with anything else corrects the reading (rejecting voids it; skipping leaves it as it was); the agent then rewrites it, and the new version goes through the same steps. The phrases that count are listed under `[agreement]` in `conventions.toml`.

A reading shown long ago and never answered is shown as "not contradicted", never as confirmed. Confirming a reading does not approve a hard-to-undo action it allows; that needs its own approval question.

Three habits make the record useful, and they belong in the same convention above:

- One item holds one instruction, written as a rule the agent can act on, with your words verbatim in `Words` and the agent's reading in `Reading`. An item that mixes two instructions is split, so that each can be confirmed, limited or withdrawn on its own.
- The agent restates its reading of an item whenever its reading could change what it does: before acting on the item, when the item changed, and when the person's words admit more than one reading. It restates one item at a time, in the form above.
- Before an action an item allows, the agent reads the whole item, not only its projection line. A projection line is a reminder; the body is the item.

## Reading proposals from a judge sidecar

Symphron can ask an external judge command to propose a reading of each message you send through
Claude Code (`[judge]` in `config.toml`, a command outside this repository):

```toml
[judge]
command = "/absolute/path/to/your-judge"
args = ["--timeout", "8"]   # optional
timeout_seconds = 8         # optional; the default is in conventions.toml
```

At the end of a turn, after the ledgers are updated, the hook judges the latest message you sent
and appends the answer to `proposals.jsonl` beside the ledgers. The proposal is not applied: your
words, readings and the record body are not changed. A judge that is missing, exits with an error,
times out, writes something that is not one JSON object, or answers with an unknown kind is
recorded as an abstention with its reason. An answer about agreement (`confirm`, `reject`,
`no_change`) is kept only when the whole message is on the record's own answer list and a
restatement is stored; otherwise it is an abstention too. Without a `[judge]` table the hook writes
no proposals.

`symphron proposals [--record NAME] [--limit N]` prints the stored proposals: one card per proposed
reading with its message, kind, confidence, reading and evidence, one line per abstention, and the
count of unrelated answers. It reads only.

`symphron proposals review [--record NAME]` lets you answer the cards in the terminal, one at a
time, newest first. Before the first card, a message whose latest answer is an abstention because
the hook's deadline was reached or the model was not loaded yet is judged again with the longer
limit `[judge] review_timeout_seconds` names (every reason it retries is on `[judge]
retry_reasons`); the new answer is appended to `proposals.jsonl` as a `rejudge` entry. For each
card:

- Enter accepts it as proposed;
- a level's number (1 for the first of `[body] levels`) accepts it with that level, and `e` then
  a line accepts it with your reading (an empty line keeps the old one); a number followed by `e`,
  such as `2e`, does both;
- `r` rejects it, `s` skips it for the next review, `q` or the end of input stops.

Each verdict is appended at once to `reviews.jsonl` beside the ledgers, with the level and reading
you kept, what the judge proposed, and the seconds the card was on screen; a reviewed message is
not shown again, and a verdict cannot be changed once stored. Symphron never edits the record body:
when the agent's projection goes out, one line after the status says how many accepted cards the
body does not yet quote and names the command below.

`symphron proposals --accepted [--record NAME]` lists those accepted cards with the level and
reading to write; a message counts as written once an item's `Words` quote appears in it verbatim,
and in no other accepted message.
`symphron proposals --stats [--record NAME]` prints the review measures: accepted and rejected
cards, the share of accepted cards whose level and whose reading you changed, the median and mean
seconds per card, and the cards and abstentions still waiting.

## Measure the effect

Count for a week without Symphron and a week with it:

- how often you restate an instruction you gave earlier;
- how often an agent acted on a reading that you then corrected.

Symphron's own records show the rest. `deliveries.jsonl` in the ledgers folder has one line per delivery, with its size and what was shortened or cut, and the projection's "To confirm" list shows the readings still waiting for you. These are signals from your own use, not a controlled comparison.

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
