## 1. Record ledger and redaction (W4.1–W4.3)

- [x] 1.1 Redact a secret whose scanner match crosses the join between two texts of a batch in both
      texts, count the piece replaced in each, validate the scanner report's shape, and fail closed
      when a reported secret is placed nowhere; done when tests cover a split secret, a wrong-shape
      report and an unplaceable secret.
- [x] 1.2 Trust `seen` only while the head file exists, retry the committed read once when a first
      append's head appears meanwhile, and let `append` compare a repeated key through a `same`
      predicate used by `store_words`; done when tests cover a missing head with `seen`, the start
      race and two differently redacted stores of one message.

## 2. Agreement state and body reader (W4.4–W4.8)

- [x] 2.1 Apply the owner's approval decision (latest answer decides; any other answer is not
      granted with its evidence; a void or corrected version shows not granted); done when tests
      cover a later refusal, a non-approving answer and a rejected approved version.
- [x] 2.2 Block promotion to not contradicted while `to_verify` is non-empty or the first own
      message after the restatement is a typed rejection; done when both cases stay awaiting.
- [x] 2.3 Fold letter case in `answer_text` and the judge's agreement check; done when lowercase
      and mixed-case English answers confirm, reject, cancel and approve.
- [x] 2.4 Check question-log rows for a known kind and string `control` and `call_id`; done when
      each bad row stops the computation with `StateFault`.
- [x] 2.5 Trim trailing whitespace in body field values and read indented section headings and
      grammar fields; done when a trailing-space edit keeps one reading version and an indented
      heading or field is read as such.

## 3. Review, judge, conventions and the JSON reader (W4.9–W4.12, W4.15)

- [x] 3.1 Clear a shared body quote for the contained or repeated accepted message, keep a card with
      no stored text waiting and print `message: not stored`; stop re-judging cleanly on Ctrl-C and
      state a missing judge once; done when tests cover each case.
- [x] 3.2 Count distinct messages in `messages_ago`, return the failure string for a stored word
      lacking a judge field from one shared field tuple, and set the stub to UTF-8; done when tests
      cover a multi-entry form message and the proposal failure status.
- [x] 3.3 Anchor the relation verbs, accept the wider separators, build the identifier patterns from
      `item_id` and rename `deadline_seconds` to `run_timeout_seconds`; done when tests cover the
      separators, the verb boundaries and the built patterns.
- [x] 3.4 Iterate the token pattern with `finditer`; done when the reader's existing tests pass.

## 4. CLI and hook (W4.13, W4.14)

- [x] 4.1 Report `LedgerFault` in every `symphron proposals` mode, list a message once from its
      latest answer, apply `--limit` per record, and fix the `record status` hint and top-level
      usage; done when tests cover a damaged ledger, a re-judged message, two records with a limit
      and the two texts.
- [x] 4.2 Show a configuration fault on every session start, count Hermes rows left to read and
      fail on unreadable rows, and state waiting control questions in the projection status line;
      done when tests cover a startup `SessionStart`, a Hermes deadline stop and a waiting count.

## 5. Verification

- [x] 5.1 Run the full suite, ruff check and format, strict OpenSpec validation and the format
      check; done when all pass.
- [x] 5.2 Obtain the independent review of the change and answer every finding in code or in the
      design; done when each finding is closed and the suite passes again.
