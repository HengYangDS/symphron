## Why

The three deliveries exist as commands (`symphron hook claude-code`, `hook codex`, `hook hermes`)
and the record reaches the agents only when a person writes each agent's hook entries by hand. The
product form's eighth piece is one command that plans, installs, checks and uninstalls those
entries, and that lands the reply form as one marked block per carrier (`product-form-v3.md`
section 5.6 and the eight-piece table): plan before writing, a numbered backup per run, atomic
writes, per-item rollback, a stop at any location someone else owns, and an uninstall that
verifies each file returns to its recorded hash.

The reply form itself is the person's text, and the repository may not carry it. The command
therefore writes the marked block from a file the person names; the product ships no copy.

## What Changes

- A command, `symphron install`, with four operations: a read-only plan (the default), `--apply`,
  `--uninstall`, and `--check`.
- The plan lists every file, entry and block the run would touch, per agent; nothing is written.
- `--apply` writes only entries whose command is exactly `symphron hook <agent>` and only the block
  between Symphron's own markers, after recording each file's before bytes under
  `$SYMPHRON_HOME/install/<run>/`; a failure part-way restores every file of that run.
- With `--reply-form PATH` the same run writes the file's text as one marked block into the
  carriers that hold text blocks: Codex's user `AGENTS.md` and Hermes's `SOUL.md`.
- `--uninstall` removes only what a run wrote, restores and verifies each file's recorded hash,
  and leaves the records, other hooks and their trust untouched.
- `--check` reports, per agent, whether the entries and the block are present, whether the
  `symphron` command is on `PATH`, and any run left unfinished.

## Capabilities

### New Capabilities

- `install`: plan-first installation, rollback and uninstall of the delivery entries and the
  reply-form block, per agent, without overwriting what someone else owns.

### Modified Capabilities

None.

## Impact

A new module `src/symphron/install.py` and one subcommand in `cli.py`; tests over invented
configuration files. Scope of this Change: Claude Code's `settings.json`, Codex's `hooks.json` and
the reply-form blocks in Codex's `AGENTS.md` and Hermes's `SOUL.md`. Hermes's `hooks:` entry is
YAML and is deferred to its own Change with its native writer; Claude Code's output style is the
person's own choice and is reported, not written.
