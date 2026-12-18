# Design

## Context

The 2026-12-17 review (plan W4.1–W4.15) lists defects in the record ledgers, the agreement
state, the body reader, the review and judge path, the delivery hooks and the CLI. Three items
had a rule to settle first; the owner decided them on 2026-12-18:

- W4.4: the latest answer to an approval question decides. A confirming option grants approval;
  any other answer shows not granted with that answer as evidence; a version whose state is
  `void` or `corrected` shows approval not granted.
- W4.5: a version is not promoted from `awaiting answer` to `not contradicted` while
  `state.to_verify` is non-empty, or when the first own message after its latest restatement is
  a typed rejecting answer under the same turn conditions as typed confirmation. It stays
  `awaiting answer`.
- W4.6: English answer lists are matched with letter case folded on both sides.

## Goals / Non-Goals

**Goals:**

- Every defect of W4 is fixed at its owning module, with a test that fails without the fix.
- The specifications state the new rules in the existing requirements.

**Non-Goals:**

- No change to the ledger format, the marker grammar or the criteria files beyond what W4 lists.
- The documentation and toolchain items are W5; the sweep of test truth is W6.

## Decisions

### Redaction across a batch join (W4.1, W4.3)

`redact_texts` still sends each batch as one newline-joined stream, because the batch scan and
the union of secrets across batches are specified and tested. For each batch the scanner's
findings are validated as a list of objects with string `Secret` and `RuleID`; a wrong shape
raises `RedactionUnavailable`. Every occurrence of a reported secret in the joined stream that
is not wholly inside one text is mapped back to the texts it overlaps, and each overlapping
piece becomes a span replaced by the mark in its text. Literal occurrences are found per text
across every secret any batch reported, longest first, as before. After the replacements, if a
reported secret was replaced nowhere and every scanned text was returned, the run fails closed
with `RedactionUnavailable` that does not repeat the secret.

### Ledger head and repeated keys (W4.2)

- The `seen` shortcut is trusted only while the head file exists; otherwise the append reads the
  committed entries itself and reports a ledger with lines and no head as a fault.
- `_committed` reads once more when it finds lines with no head and the head has appeared in the
  meantime, which is the window of another process's first append.
- `append` takes an optional `same(stored, incoming)` predicate. `store_words` passes a
  comparison through the redaction marks, so two concurrent stores of one message that redacted
  it differently count the second as present instead of failing the batch.

### Agreement state (W4.4–W4.7)

- Approval answers are collected as time-ordered candidates beside the agreement candidates; the
  latest answer decides and two conflicting answers at one moment raise `StateFault`. After the
  final states are known, a version that is `void` or `corrected` shows approval not granted with
  no approval evidence.
- The typed message check is shared between typed confirmation and typed rejection; a rejection
  blocks the promotion of its version, as does a non-empty `to_verify`.
- `answer_text` folds case with `casefold()`, so every list of answers and the judge's agreement
  check match case-insensitively; Chinese entries are unchanged.
- Question-log rows are checked after `checked_rows`: `kind` must be `question` or `restatement`,
  and a present `control` or `call_id` must be a non-empty string.

### Body reader (W4.8)

Field values are stored with trailing whitespace removed, and a continuation joins with the
existing value trimmed too. The section, field and bold-label checks run on the stripped line
with the `indent < 4` guard, so up to three leading spaces count as before for item headings.
The unreachable fallback on the Plan's first word is dropped.

### Review, judge and the stub (W4.9, W4.10, W4.15)

- A body quote counts for a card when it occurs in that card's message and in no other accepted
  message; when the card's message is part of another accepted message or repeated, no quote can
  be unique to it, so any quote in it counts. A card with no stored text stays waiting and
  `--accepted` prints `message: not stored` for it.
- `rejudge` catches `KeyboardInterrupt` around each judge call, prints that the rest stay for
  the next review and stops; when no judge is configured, it says so once and stops.
- `last_restated` counts distinct messages by `(message_id, timestamp)`; `propose` returns the
  failure string for a stored word that lacks a judge field instead of raising, sharing one
  field tuple with `message_from_word`.
- The test stub reads standard input as UTF-8 bytes and writes its saved payload in UTF-8.

### Conventions (W4.11)

`conventions.toml` keeps the identifier form once in `body.item_id`; `marker`, `approval_marker`,
`body.heading`, `body.serves` and `body.limited_by` are templates whose `{id}` and `{prefix}`
placeholders `conventions()` fills in. The relation patterns start with a word boundary and
accept `, `, `,`, ` and `, `, and `, `、`, ` 和 ` and ` & ` between identifiers.
`deadline_seconds` becomes `run_timeout_seconds`, documented as the limit of one scanner run.

### CLI, hook and JSON reader (W4.12–W4.14)

- `_proposals` catches `LedgerFault` around all ledger-reading modes and reports it like its
  other faults; its listing reads `latest_answers`, so a re-judged message is one card; `--limit`
  resets for each record; the `record status` hint names `--until YYYY-MM-DD`; top-level usage
  lists every command `main` dispatches.
- A configuration fault is returned as the system message on every `SessionStart` (Claude Code
  and Codex), whatever its source.
- The Hermes update raises `UnknownFormat` on unreadable rows and returns the number of rows
  left to read; `reach()` states rows still to read when the status carries them, and states how
  many control questions wait for their result when `waiting` is positive.
- `_refuse_past_the_limit` iterates the token pattern with `finditer` instead of building the
  list `findall` returns.

## Risks / Trade-offs

- Readings already stored with trailing whitespace get one new version after W4.8, as the review
  noted. The body is the source of truth and the new hash matches the trimmed body.
- Redacting through union secrets still makes a text's marks depend on the batch, but the
  repeated-key comparison through marks makes storage order-independent.

## Verification

- Each item has a failing test first in its owning test module; the full suite, the strict
  OpenSpec validation and the format checks run after implementation.
- An independent review of the whole change runs before archive; its findings are answered in
  code or in this design.

## Independent review findings and answers

The review of `b233c23` raised seven findings; all are answered:

1. **Indented list under a body field drops the items** (`view.py`). Fixed: an indented `- `
   line when a grammar field is open continues that field rather than starting a new field parse.
   Test: `test_an_indented_list_under_a_field_continues_the_field`.
2. **Typed rejection blocks promotion permanently, even after a later restatement** (`state.py`).
   Fixed: a rejection is recorded only when the rejected restatement is `latest[key]`; a later
   restatement resets the window.
   Test: `test_a_typed_rejection_before_a_later_restatement_does_not_block_promotion`.
3. **Hermes `Unfinished` during storing does not carry remaining rows** (`hook.py`). Fixed:
   `_hermes_work` catches `Unfinished` from `store_words` and re-raises it with
   `behind_rows = found.remaining + stop.left`; `_update` writes that field into the status.
   Test: `test_a_turn_end_stopped_while_storing_counts_the_rows_to_read_again`.
4. **Top-level usage advertises `--plan`, which the parser refuses** (`cli.py`). Fixed: usage
   now matches `_install`'s own usage string.
   Test: `test_top_level_usage_names_the_flags_install_takes`.
5. **`\b` before relation verbs does not fire after a Chinese character** (`conventions.toml`).
   Fixed: `\b` replaced by `(?<![A-Za-z])` in `serves` and `limited_by`.
   Tests: `test_a_relation_verb_after_a_chinese_character_is_read`.
6. **A reported secret that is a substring of another reported secret is never counted as used**
   (`redact.py`). Fixed: when a span is replaced, every reported secret found within that span is
   also marked used.
   Test: `test_a_reported_secret_inside_another_one_is_redacted_with_it`.
7. **A field continued from an empty label line acquires a leading space** (`view.py`). Fixed by
   the same change as finding 1: the joined value is stripped.
   Test: `test_a_field_continued_from_an_empty_value_starts_with_its_text`.
