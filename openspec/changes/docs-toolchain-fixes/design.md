# Design

## Context

The audit plan's W5 lists eleven documentation and toolchain items. Each was re-read against the
current text before any edit, and six of them (W5.1, W5.2, W5.5, W5.6, W5.7, W5.9) name wording
that the guides already carry: the `install --check` paragraphs, the typed-confirmation sentence,
the body-defects condition, the Codex and Hermes question-log note, and the unconfirmed-state
sentence are all present and correct in both languages. W5.9's test command appears in README,
AGENTS.md and the mise `check` task, each serving its own reader (a user, an agent, a runner), and
no consumer of one copy reads another, so the three stay. Five items leave real gaps.

## Goals / Non-Goals

**Goals:**

- Every snippet shown to the reader parses as the configuration the product reads.
- A reader can locate `config.toml` from the guide alone, before meeting `[judge]`.
- The repository's language rule states its standing exception.
- The toolchain's `fix` verb states its relation to the locked setting.
- The Chinese guide counts the `--stats` measures truthfully.

**Non-Goals:**

- No change to any source file, specification, test or ledger format.
- No restructuring of the guides beyond the sentences these items touch.
- No deduplication of the test command across README, AGENTS.md and mise.

## Decisions

- **Case snippet (W5.4).** The snippet gains the `[[record]]` table header above the `sessions`
  line, exactly as the configuration parser reads it; the surrounding prose already says the id
  is added to the record, so no sentence changes.
- **Configuration location (W5.8).** The guides state the location once, in the sentence that
  already places the ledgers under `records/<name>/` in the folder that holds the configuration:
  that folder is `~/.config/symphron/` unless `SYMPHRON_HOME` names another. This is the earliest
  point both guides name the configuration, so the reader learns the path before the `[judge]`
  section.
- **Language rule (W5.3).** `AGENTS.md` keeps its one line and appends the exception as a clause:
  documents are in English, with the Chinese guides and case under `docs/zh/` as the standing
  exception. One owner, the repository's own entry file.
- **Toolchain comment (W5.10).** The `fix` task's comment gains one sentence: `locked = true`
  binds `mise install` to the tracked lock, and `fix` is the verb that regenerates that lock, so
  the pairing is the intended shape, not a contradiction.
- **Stats wording (W5.11).** The Chinese sentence drops the count "三项" and names the groups it
  already lists; the English sentence counts no number and stays.

## Risks / Trade-offs

- The English and Chinese guides drift in wording → each edit is applied to both languages in
  the same batch, and the diff review checks the pairs.
