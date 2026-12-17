# Design

## Context

The audit report of 2026-12-17 names five defects at `25faecb`. Their code, read in the lane:

- `judge.propose` judges the raw `Message` the extraction returned and `answer_entry` writes its
  `sha256` and `question` into `proposals.jsonl`; `_payload` sends `message.text` and the previous
  agent turn's text as they came, so a token the words store redacted returns through
  `evidence_span` and a raw-text hash is kept.
- `store_words` sends only `message.text` to `redact_texts` and writes `question` as it came.
  `state.compute` matches a control answer to a question by the question's exact text, so a
  question with a token stored redacted in `questions.jsonl` never matches the same question
  stored raw in `words.jsonl`.
- `redact_texts` runs `gitleaks stdin` in the hook's working directory. gitleaks reads
  `.gitleaks-rules.toml` and `.gitleaksignore` there, honours `GITLEAKS_CONFIG` and `gitleaks:allow` in
  the text, and `redact_texts` applies each batch's findings to that batch's texts only.
- `store_words` re-scans every stored message with `redacted > 0`; a message redacted because its
  batch held the text that made gitleaks find the secret yields nothing when scanned again, so
  the incoming text differs from the stored one and `append` raises `RewrittenWords`. In the
  Claude Code update that is a fault that keeps the cursor from moving. `store_questions`
  compares a stored question with the incoming one whole, so a redacted question is scanned
  again the same way.
- `_CodexWalk.state()` writes `completed` items, whose dicts hold the item's `text`, into the
  cursor under `cursors/codex/`.
- `extract.ClaudeCodeWords` compiles `\s*(?:<(tag)>.*?</\1>\s*)+` for reminder-only blocks; on a
  block that starts with many reminder blocks and ends with typed text the full match backtracks
  exponentially (20 blocks 0.265 s here, each further block about four times slower).
- `extract_codex._question_replies` treats any text holding `opened` anywhere as a wrapper and
  raises `UnknownFormat` unless the text starts and ends with the tags; a pasted log line that
  mentions the opening tag stops every later read of that log.

## Goals / Non-Goals

**Goals:**

- Every text that reaches a ledger the product keeps is the redacted form, and the judge never
  sees a raw text.
- What the scanner finds does not depend on the working directory, the environment or the text.
- No stored message is scanned a second time, and a re-store is never an error for a message
  already stored with a redaction.
- No cursor the product writes holds raw message text of the Codex type.
- The reminder match and the wrapper test finish in time linear in the input and keep every
  verdict the specs state.

**Non-Goals:**

- The Claude Code cursor's `offered` question, button labels and `held` question texts: they are
  agent-written, hold no message of the person, and are redacted when stored in
  `questions.jsonl`. A later Change can cover them.
- A secret whose gitleaks context is in an earlier store: the union is per store, as the audit
  states the limit.
- Findings 2 (form answers that are not text), 6 (case-insensitive record names) and the rest of
  the report after the first five.

## Decisions

### 1. The judge reads the stored words entry

`propose` receives the extracted messages of the update as before, chooses the latest group's
last message, and then looks that message up among the words entries the update stored
(`Ledgers.words`, or the ledger read once when the hook has no snapshot). The lookup is the same
match the words store uses: the same agent, session, record id and time, and for a form answer the
same question with its redaction marks standing for any text. The message sent to the sidecar and
recorded in the proposal entry is built from the stored entry by `judge.message_from_word`, the
helper `review._message` used for a re-judged message, moved so both paths build the same
`Message`. Its `text`, `sha256` and `question` are the stored ones: the redacted text, the hash of
the redacted text, the redacted question. `answer_entry` therefore writes the redacted question
and the redacted hash, and a sidecar can only echo a redacted span. When the stored entry cannot
be found or named, `propose` returns without writing a proposal, as it does for a message with no
judge: there is no stored message to judge.

`_payload` also redacts the previous agent turn (`context.previous_agent_message`) with
`redact_texts` before it is sent. The turn is text of the session record, not of the words ledger,
and the sidecar's answer can echo it. `_payload` takes the hook's `deadline`; when the deadline
has passed the scan returns nothing and the context is left out rather than sent raw. `review`
calls `judge_message` without a deadline, so the scan uses the scanner's own limit there.

Alternatives considered: redacting the payload in `hook` before calling `propose` (the review path
would still send raw context, and the hook would need the stored text anyway); redacting the
sidecar's answer before storing it (the sidecar already saw the raw text and the raw hash was
already written). Sending the stored entry removes the raw text at its source.

### 2. A control reply's question is scanned with its text

`store_words` sends `message.text` and, when the message has a `question`, the `question` to one
`redact_texts` call, interleaved message by message. A message counts as scanned only when both of
its texts are in the returned prefix; the stored `question` is the redacted one and `redacted`
counts the places replaced in both. `word_key` is unchanged: it is computed on the stored entry,
whose question is the redacted one.

### 3. The scanner runs with a packaged configuration from an empty directory

A new `src/symphron/gitleaks-rules.toml` holds the scanner's default rules (`[extend] useDefault = true`)
and nothing else. `redact_texts` runs every gitleaks call with `--config <packaged gitleaks-rules.toml>`,
with `--ignore-gitleaks-allow` on the `stdin` call, and with `cwd` set to a fresh
`tempfile.TemporaryDirectory()` that is removed after the scan. Verified here on 2026-12-17 with
gitleaks 8.30.1: in a directory holding `.gitleaks-rules.toml` allowlisting `ghp_` and a matching
`.gitleaksignore`, an unpinned call finds nothing for a GitHub token; the pinned call from the
empty directory finds it, also with `GITLEAKS_CONFIG` pointing at the allowlist and with
`gitleaks:allow` in the text. `gitleaks version` runs without the config flag; the flag is on the
`stdin` call only.

The alternatives: passing `-i` for the ignore file (it does not stop the working directory's
`.gitleaksignore`); clearing gitleaks' environment (the working directory still applies); running
gitleaks from `/` (a shared directory whose own files can change and which the person may not have
write access to create files in). A private temporary directory has none of those.

### 4. One store's secrets apply to every text of the store

`redact_texts` collects the findings of all batches it runs in one call, then replaces each
secret found in any batch in every text that batch scan returned. A secret gitleaks reports only
in text A is now also replaced in text B of the same store when B holds the same string, whatever
batches they fall in. Verified here: `api_key = "Zq8v9Xk2Lm4Np6Qr8St0"` is reported as
`generic-api-key`; `I rotated Zq8v9Xk2Lm4Np6Qr8St0 today` is not reported alone. A deadline that
stops the scan between batches still returns the texts of the finished batches, each with the
secrets those batches reported.

### 5. A stored redaction is matched, not scanned again

`redact_texts` builds the mark pattern from the conventions' `mark` template: `record`'s
`redacted_matches(stored, raw)` is true when `raw` equals `stored` with each `[已遮:<rule>]` mark
replaced by any text (`.*?` between the escaped literal pieces, full match, dot matches newline).
With no mark in `stored` it is string equality.

`store_words` indexes stored entries by `(agent, session, message_id, timestamp)`. For each
incoming message it compares against the candidates:

- A stored entry with `redacted == 0` matches when it is exactly the incoming entry, as before.
- A stored entry with `redacted > 0` matches when its fields other than `text`, `question`,
  `sha256` and `redacted` are the incoming ones and `redacted_matches` holds for `text` and for
  `question` (both absent, or each present and matching).
- A form answer (a pair in `form_controls()`) whose question matches no candidate is a fresh
  message: form answers are told apart by their question. Every other incoming message whose
  identity is stored and does not match stops the store with `RewrittenWords` naming the identity
  tuple without the question, so a raw question never enters an error text.

Matched messages are counted as present and not added to the scan or the batch. The `rescan` list
is gone; `append` still refuses a batch entry that differs from a stored one under the same
`word_key`. The same helper `redacted_matches` is used by `store_questions`: a stored question
with `redacted > 0` that matches the incoming question's text and fields is present; an unredacted
one is compared as before; a stored entry that matches neither stops the store with
`RewrittenWords`. A store stopped at its deadline and re-read now finds its already stored
messages matched and scans only what is new.

### 6. The Codex place holds no message text

`_CodexWalk` keeps `text` in memory on completed items collected in the current read, because
`finish` compares it with the message of the same read. `state()` writes each completed item as
its `id` and `timestamp` only, and `_CodexWalk.__init__` reduces items loaded from a place to those
two fields, so a place written by the previous version loses its raw text on the next write. A
waiting item loaded from the place has no text to pair with a later message; it waits in the place
as before and the read goes on. Within one read, pairing is unchanged. The codex extraction spec's
scenario for a completed item that arrives after its message states the item waits without its
text.

### 7. The reminder pattern is linear

`ClaudeCodeWords` compiles `\s*<({tags})>.*</\1>\s*` with `re.S` instead of the repeated group
`(?:\s*<tag>.*?</tag>\s*)+`. With one tag the two full-match the same texts: both require the
block to start with the opening tag (after whitespace) and end with the closing tag (before
whitespace), and both let the body reach the last closing tag. The greedy `.*` never backtracks
into a nested repetition, so the match is linear. The audit measured the same verdict on 200,000
random texts and 13 ms on 200,000 blocks.

### 8. A question-control wrapper starts with its opening tag

`_question_replies` returns `None` unless the stripped text starts with `opened`; a text that
starts with `opened` must end with `closed` and hold a JSON array of items or raise
`UnknownFormat`. A text that holds the tag inside other text is the person's text, returned as
pending like any other message. The whole text is still the wrapper, so the spec's "wrapper in
another form" cases (no closing tag, no JSON array, a malformed item) still stop the run.

## Risks / Trade-offs

- A stored redacted text is matched by finding its literal pieces in order, each compared
  literally, so the matching cost stays linear in the text and the number of marks.
- The union of one store's secrets applies to every text of that store; a store scanning many
  texts pays one pass over each scanned text per distinct secret. The scanner's runs stay one per
  batch.
- Redacting the context turn adds one gitleaks run per judged Stop, about 22 ms measured here.
- Dropping the waiting item's text means a completed item that truly precedes its message in a
  log cannot pair with it; the log order is message then completed item, and the audit found the
  waiting item is what the current code already never pairs in the observed logs.

## Verification

`tests/test_record.py`: a question with a secret is stored redacted; two texts in different
batches sharing one secret both hold the mark; a directory with an allowlist config and ignore
file, `GITLEAKS_CONFIG`, and a `gitleaks:allow` comment do not stop redaction; a stored redacted
message stored again without its neighbour is present and not scanned; a re-store in another batch
finds the secret. `tests/test_judge_proposals.py`: the sidecar receives the redacted text, hash and
question; a proposal carries no token; the previous turn's token is redacted.
`tests/test_extract_codex_place.py`: the place JSON holds no completed-item text and the item still
waits. `tests/test_extract_codex_question_control.py`: a mention inside text is pending text; the
malformed wrappers still stop. `tests/test_extract_claude_code.py`: many reminder blocks before
typed words finish within a time bound and keep the words.
