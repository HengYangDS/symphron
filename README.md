# Symphron

Symphron is the Greek σύμφρων, of one mind: what a person and their agents are when a reading of the person's words has been confirmed.

Symphron keeps a person's instructions in force across their coding agents. It stores the person's words verbatim with where they came from, lets an agent write its reading of them as a marked reading, records whether the person confirmed that reading, and puts the agreed record in front of Claude Code, Codex and Hermes through each agent's own hooks.

Each release and what it holds is listed in [CHANGELOG.md](CHANGELOG.md). The repository is published at <https://github.com/HengYangDS/symphron> and, in its organization, at `dig/misc/tools/agent-collaboration/symphron` on GitLab.

## Run the tests

```bash
PYTHONPATH=src python3.12 -m unittest discover -s tests
```

## License

MIT, as [LICENSE](LICENSE) grants it.
