## Why

The whole-repo audit of 2026-12-17 found that secrets leave the redacted ledgers by three paths
and that three inputs stall an update for good. The words ledger masks a token before storing it,
but the judge is sent the raw extracted message, so its answer can carry the token back into
`proposals.jsonl` beside the hash of the unredacted text; a control reply's question is stored as
it came; and the Codex cursor keeps the raw text of completed items waiting for their message.
gitleaks reads the working directory's `.gitleaks.toml` and `.gitleaksignore`, the
`GITLEAKS_CONFIG` environment variable and `gitleaks:allow` comments, so whether a secret is
removed depends on where the person is typing. The reminder pattern backtracks exponentially on
a text block holding many reminder blocks followed by typed words; a message that only mentions
the Codex question-control wrapper's tag stops extraction; and a stored message whose redaction
depended on a text stored beside it is recognised by scanning it again, which finds nothing the
second time and stops every later store for that session with `RewrittenWords`.

## What Changes

- The judge is given the stored words entry: the redacted text, the redacted question and the hash
  of the redacted text. The context text it is sent is redacted the same way, so nothing a
  secret-bearing message or turn holds reaches the proposals ledger.
- The words store scans a control reply's question in the same run as its text and stores the
  redacted question.
- The secret scanner runs with a configuration packaged with the product, from an empty directory
  of its own, and ignores `gitleaks:allow` comments. Every secret any batch of one store reports
  is applied to every text of that store.
- A message stored with a redaction is recognised on a re-store by its stored text and question,
  each mark standing for any text, and is not scanned again. The questions store recognises a
  re-stored redacted question the same way. A control answer binds the question shown when the
  two ledgers redacted different places of the question.
- An answer of a form keeps its position among the form's answers in its words, proposal and
  review entries, so two answers whose questions redact to the same text stay apart.
- The Codex place keeps a completed item waiting for its message as its id and time only, also
  when the log has not grown since the place was written.
- The scanner floor is gitleaks 8.30.1, the version the flags and packaged configuration were
  verified on.
- The reminder pattern matches the same texts in linear time.
- A Codex message is a question-control reply only when its text starts with the wrapper's
  opening tag; a message that holds the tag inside other text is returned as the person's text.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the words and questions stores redact a question, apply one store's findings to every
  text of the store, scan only new messages, recognise a stored redaction by its marks, keep a
  form answer's position, and bind a redacted question to its control answer.
- `delivery`: the judge sends the stored redacted message and redacted context, and a form
  answer's proposal keeps its position.
- `extraction`: the Codex place holds no message text, the question-control wrapper is recognised
  by its opening tag alone, and the reminder pattern is linear.

## Impact

- Code: `src/symphron/record/record.py`, `src/symphron/record/__init__.py`,
  `src/symphron/record/state.py`, `src/symphron/extraction/questions.py`,
  `src/symphron/extraction/extraction.py`, `src/symphron/delivery/judge.py`,
  `src/symphron/delivery/review.py`, `src/symphron/extraction/extract.py`,
  `src/symphron/extraction/extract_codex.py`, `src/symphron/cli.py`, `src/symphron/conventions.toml`,
  a new `src/symphron/gitleaks-rules.toml`, and the `AGENTS.md` Commands line.
- Tests: `tests/test_record.py`, `tests/test_record_secrets.py`, `tests/test_judge_redaction.py`,
  `tests/test_judge_proposals.py`, `tests/test_judge_proposal_errors.py`,
  `tests/test_judge_context.py`, `tests/test_state_approval.py`, `tests/test_extract_codex_place.py`,
  `tests/test_extract_codex_question_control.py`, `tests/test_extract_claude_code.py`, and the
  hook tests that build the judge's input.
- Formats: an answer of a form gains `index`, its position among the form's answers, in its words
  entry and its proposal and review entries; entries without it keep their keys. An old Codex
  place is read and its completed-item text dropped on the next read, also when the log has not
  grown. Out of scope: the Claude Code cursor's offered question and held question texts
  (agent-written, redacted when stored), a secret whose scanner context arrives in an earlier
  store, and findings 6 to 20 of the audit report.
