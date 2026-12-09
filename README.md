# Symphron

Symphron is the Greek σύμφρων, of one mind: what a person and their agents are when a reading of the person's words has been confirmed.

Symphron keeps a person's instructions in force across their coding agents. It stores the person's words verbatim with where they came from, lets an agent write its reading of them as a marked reading, records whether the person confirmed that reading, and puts the agreed record in front of Claude Code, Codex and Hermes through each agent's own hooks.

Each release and what it holds is listed in [CHANGELOG.md](CHANGELOG.md). The repository is published at <https://github.com/HengYangDS/symphron> and, in its organization, at `dig/misc/tools/agent-collaboration/symphron` on GitLab.

## Install

```bash
symphron install            # show what would be written, and write nothing
symphron install --apply    # write each agent's entries and one record
symphron install --check    # report the state, and change nothing
symphron install --uninstall
```

`--check` reports each agent's entries, whether Codex and Hermes will run them, the `symphron`
command the hooks call, the folder the records are read from, and any run that was not released.

Hermes runs its hooks in the Hermes gateway process, not in the shell that runs `symphron`, and
the gateway's environment selects the records folder (`SYMPHRON_HOME`, or `~/.config/symphron`).
Set that variable where the gateway starts: set in a shell, it moves what the CLI reads and not
what the hooks read. `--check` prints the folder it read.

## Run the tests

```bash
PYTHONPATH=src python3.14 -m unittest discover -s tests
```

## License

MIT, as [LICENSE](LICENSE) grants it.
