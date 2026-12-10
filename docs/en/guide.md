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
| Moving to another agent                     | It starts from its own instruction files          | Its session is listed under the same record and receives the same projection                                                          |
| The agent's reading of a short instruction  | Formed and acted on silently                      | Written into the record and shown as "to confirm" until you confirm it                                                                |
| A reading you correct                       | The old reading stays in the conversation history | The corrected version leaves the projection; only your words are shown until the agent writes a new reading                           |
| Your words                                  | Paraphrased in summaries                          | Stored once, verbatim, in an append-only ledger; text that gitleaks reports as a secret, such as a key or a password, is masked first |

## Install

You need [uv](https://docs.astral.sh/uv/), [gitleaks](https://github.com/gitleaks/gitleaks) (without it Symphron stores nothing; the minimum version is under `[redaction]` in [`conventions.toml`](../../src/symphron/conventions.toml)), and at least one of Claude Code, Codex or Hermes.

1. Install the command from a release tag. The tags, and what each release holds, are listed in [`CHANGELOG.md`](../../CHANGELOG.md).
   ```bash
   uv tool install "git+https://github.com/HengYangDS/symphron@<tag>"
   ```

   uv chooses a Python that satisfies the project's `requires-python`.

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

The configuration lives in `~/.config/symphron/config.toml`, or in the folder `SYMPHRON_HOME` names:

```toml
[[record]]
name = "main"
body = "/absolute/path/to/record.md"
sessions = ["<session id>"]
until = 2031-06-30
```

Symphron serves only the sessions listed, and only until `until`. Add a session's id when you start working in it: for Claude Code it is the name of the transcript file under `~/.claude/projects/<project folder>/`, without `.jsonl`; for Codex it is the id at the end of `rollout-<time>-<id>.jsonl` under `~/.codex/sessions/<year>/<month>/<day>/`; `hermes sessions list` shows Hermes's. Hermes runs its hooks in its gateway process, so if you set `SYMPHRON_HOME`, set it where the gateway starts; `--check` prints the folder it read, which is not necessarily the gateway's.

The ledgers (your stored words, the questions agents showed you, the versions of each reading and a log of deliveries) are kept under `records/<name>/` in the folder that holds the configuration.

## Daily use

On every prompt, and after compaction or resume, the agent receives the projection: your verified words and confirmed readings under "Basis", everything else under "To confirm" with its state. At the end of each turn Symphron stores your new words and the questions the agent showed you.

Give your agents this convention, in your reply form or instruction file:

```text
When you restate how you read an item of my record, restate one item per message:
I read this as: [<ID> v<N>] <the reading, exactly as written in the record body>
<N> is the reading's latest version in readings.jsonl in the record's ledgers folder.
My confirming a reading never approves an action.
```

You confirm a reading by choosing a confirming option in the agent's question control, or, when the agent has restated one item, by starting your next message with a confirming phrase such as "Yes" followed by punctuation, a space or nothing. Answering the control with anything else corrects the reading (rejecting voids it; skipping leaves it as it was); the agent then rewrites it, and the new version goes through the same steps. The phrases that count are listed under `[agreement]` in `conventions.toml`.

A reading shown long ago and never answered is shown as "not contradicted", never as confirmed. Confirming a reading does not approve a hard-to-undo action it allows; that needs its own approval question.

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
