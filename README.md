# symphron

Symphron is the Greek σύμφρων, of one mind: what a person and their agents are when a reading of the person's words has been confirmed.

A clerk and interpreter between one person and their coding agents. It keeps the person's words verbatim with where they came from, lets the agent write its reading of them as a marked reading, records whether the person confirmed that reading, puts the agreed items in front of each agent when it acts, and turns results into a report the person can decide on.

The first release is 0.1.0: extraction for Claude Code, Codex and Hermes session records, the record's append-only ledgers, and the Codex delivery check. The repository is published at <https://github.com/HengYangDS/symphron> and, in its organization, at `dig/misc/tools/symphron` on GitLab.

## Run the tests

```bash
PYTHONPATH=src python3.12 -m unittest discover -s tests
```

## License

MIT, as [LICENSE](LICENSE) grants it.
