## Why

The words ledger keeps a person's words verbatim and is meant to live in a git history, where a stored secret cannot be taken back. A person sometimes pastes a token or a key into a prompt. The agreed record format says words are redacted before they are written and the redacted places are marked, never deleted (notes, `record-format.md` section 2). The ledger built today writes the text as extracted.

## What Changes

- Before words are stored, each text is scanned for secrets; every match is replaced by a mark that names the rule and keeps the text around it. The stored hash is the hash of the redacted text; the entry says how many places were redacted.
- The scan uses gitleaks, the scanner already installed on this host, through its `stdin` mode, rather than a rule set of our own.
- If the scanner is missing or fails, nothing is stored: the store refuses instead of writing unredacted words.

## Capabilities

### Modified Capabilities

- `record`: words are redacted before they are stored.

## Impact

`record.py` gains the redaction step; a new requirement in the `record` spec. A runtime requirement on the `gitleaks` executable (8.x), stated here because the repository is otherwise standard library only; its path and minimum version are read from `conventions.toml`, not from code.

Out of scope: redacting the question log (it holds what agents wrote, which the same scan can cover later), and choosing or tuning gitleaks rules.
