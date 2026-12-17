## 1. The judge reads the stored words entry

- [x] 1.1 Write failing tests that a judged message and the previous agent turn holding a token
  are sent to the sidecar with the token replaced by a mark, that the proposals entry holds the
  redacted question and the hash of the redacted text and no token, and that a stored redaction is
  found despite its mark; done when they fail on the current code.
- [x] 1.2 Move `review._message` to `judge.message_from_word`, have `propose` look up the chosen
  message's stored words entry and judge the message built from it, and redact the context turn in
  `_payload` under the hook's deadline; done when 1.1 and the whole suite pass.

## 2. A control reply's question is redacted with its text

- [x] 2.1 Write a failing test that a control reply whose question holds a token is stored with
  the question redacted and the place counted, and that its answer matches the question stored
  redacted in `questions.jsonl`; done when it fails on the current code.
- [x] 2.2 Scan `text` and `question` together in `store_words`, count both in `redacted`, and
  store the redacted question; done when 2.1 and the whole suite pass.

## 3. Scanner pinned to the packaged configuration

- [x] 3.1 Write failing tests that a working directory holding an allowlisting `.gitleaks-rules.toml`
  and a matching `.gitleaksignore`, a `GITLEAKS_CONFIG` allowlist, and a `gitleaks:allow` comment
  in the text still leave the token replaced; done when they fail on the current code.
- [x] 3.2 Add `src/symphron/gitleaks-rules.toml`, run gitleaks with `--config` to it from a fresh empty
  directory, and pass `--ignore-gitleaks-allow` to the `stdin` call; done when 3.1 and the whole
  suite pass and the packaged file is in the wheel.

## 4. One store's secrets, and stored redactions matched

- [x] 4.1 Write failing tests that two texts in different batches of one store sharing a secret
  both hold the mark, that a stored redacted message stored again without the text its batch held
  is reported present and not scanned, that a re-store in another batch leaves no token in clear,
  and that a stored redacted question is not scanned again; done when they fail on the current
  code.
- [x] 4.2 Collect all batches' findings in `redact_texts` before replacing, add
  `redacted_matches` and the stored-entry match to `store_words`, drop the rescan, and use the
  magic match in `store_questions`; done when 4.1 and the whole suite pass.

## 5. The Codex place holds no message text

- [x] 5.1 Write a failing test that the place after a read of a completed item that waits holds
  its id and time and no text, and that a place written with text is read and loses it on the
  next write; done when it fails on the current code.
- [x] 5.2 Write completed items into the place as id and time only, and reduce loaded items to
  those fields; done when 5.1 and the whole suite pass.

## 6. The reminder pattern is linear

- [x] 6.1 Write a failing test that a message text of many reminder blocks followed by typed
  words keeps the typed words and finishes under a half-second bound; done when it fails (or
  outlasts the bound) on the current code.
- [x] 6.2 Replace the reminder pattern with `\s*<({tags})>.*</\1>\s*`; done when 6.1 and the
  whole suite pass.

## 7. The Codex wrapper starts a message

- [x] 7.1 Write a failing test that a typed message holding the wrapper tag inside other text is
  returned as the person's text; keep the tests that stop on a malformed wrapper that starts with
  the tag; done when the new test fails on the current code.
- [x] 7.2 Treat a text as a wrapper only when it starts with the opening tag; done when 7.1 and
  the whole suite pass.

## 8. Documentation and review

- [x] 8.1 Record the change in `CHANGELOG.md` under `[Unreleased]`, and state in `AGENTS.md`
  Commands to reinstall only on a clean tree and compare with `git archive <landed head>`; done
  when both name the behavior above.
- [x] 8.2 Answer the independent review of the whole change; done when every finding is answered
  in code or in `design.md`.
