## Context

The 2026-12-24 committee consensus (product form, section 二) set the split: hooks hold the
invariants; commands do the deterministic operations; the convention is the short standing rule;
skills hold only the flows that need judgement. It named two skills and ruled out a skill per
command, capture, projection or confirmation skills, SWOT or 5W1H skills, and reply-template
skills. It also required that installation and version have one source with the CLI, and that the
record stay correct when a skill is not loaded.

## Goals / Non-Goals

**Goals:** the two skills ship inside the wheel; `symphron install` writes them for each present
agent, `--check` compares each installed copy with the running command's text, and `--uninstall`
restores or removes what the run wrote; a skill that is absent or from another version is named.

**Non-Goals:** scripts inside a skill, a plugin or marketplace package, a report item type, a
change to the convention text, and installing for an agent whose configuration is absent.

## Decisions

- **One source for the text and its version.** Each skill is `src/symphron/skills/<name>/SKILL.md`
  inside the package, read with `importlib.resources`. The installed copy is that text verbatim,
  so the running command's version is the skill's version and no separate version field exists.
- **Same presence rule as hooks.** A skill is written only for an agent whose configuration file
  exists; an absent agent gets no skills, as it gets no hook entries.
- **The install owns the exact bytes.** An existing file with other text is reported `different`
  (plan: `would replace`) and replaced on apply with the run's backup; uninstall restores the
  bytes that were there before, or removes the file and its skill folder when the run created it.
- **A created skill folder is pruned when empty.** Uninstall and rollback remove the skill folder
  only when it is empty, so nothing the person put there is touched.
- **Skills never change the ledger by themselves.** Their text tells the agent to call
  `symphron item`, `symphron destination` and `symphron record`; hooks still capture the words
  and the command still refuses words it cannot find.

## Risks / Trade-offs

- Codex and Hermes skill discovery was checked only against their skills folders on this host
  (`~/.codex/skills/<name>/SKILL.md`, `~/.hermes/skills/<name>/SKILL.md`); a client that stops
  reading a plain folder would leave the skill unlisted while `--check` still says `matching`.
- A skill folder managed as a symbolic link by another tool would be written through, as the
  install already does for dotfile links; the run's backup and uninstall still restore it.
