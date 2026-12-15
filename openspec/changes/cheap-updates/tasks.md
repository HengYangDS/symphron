## 1. The scanner reads a batch of texts

- [x] 1.1 Write failing tests: several texts reach the scanner in one run; the texts of a batch the deadline stops are the finished batches' only. Done when each fails before the change and passes after.
- [x] 1.2 Add `redaction.batch_texts = 32` to the conventions and take the texts in batches in `redact_texts`. Done when the whole suite passes.
- [x] 1.3 Measure `redact_texts` on 500 invented texts against one run per text. Done when the number of scanner runs equals the batch count and the recorded time is reported in the change.

## 2. A Codex read that continues

- [x] 2.1 Write failing tests: a second read over a log that grew returns only the new messages; a log shorter than the place, or one whose last line read changed, is read from its start; a final line without its line feed is left; the thread and its turns survive the place; an id seen in an earlier read stops the read; a completed item that arrives after its message waits in the place. Done when each fails before the change.
- [x] 2.2 Add `Read` and `read_codex(path, place)` with the state the pairing carries, keeping `extract_codex(path)` as the whole read. Done when the extraction tests pass unchanged.
- [x] 2.3 Store the Codex place beside the ledgers in the Codex hook and read from it, keeping it unmoved when nothing was stored. Done when a hook test shows the second turn's read begins after the first's last line and a stopped store leaves the place unwritten.

## 3. A Hermes read that continues

- [x] 3.1 Write failing tests: a second read over a store that grew returns only the new messages; rows of another session do not hide this session's; a copy of an ancestor's message is not returned again; a copy with another text stops the read naming the uid; a row of a role the criteria do not know stops the read; an answer stored since the last read comes with its question. Done when each fails before the change.
- [x] 3.2 Add `read_hermes(path, session, place)` to `extract_hermes.py`, keeping `extract_hermes(path)` as the whole read, grouping the new rows' messages with the copies the session's branch ancestors hold. Done when the extraction tests pass unchanged.
- [x] 3.3 Store the Hermes place beside the ledgers in the Hermes hook. Done when a hook test shows the second turn's read begins after the last row it returned.

## 4. One unused parameter

- [x] 4.1 Remove `state` from `install.plan` and from its callers in `cli.py` and the tests. Done when the suite passes and no caller passes it.

## 5. Gates and release notes

- [x] 5.1 Update the specs of `record`, `extraction` and `delivery` as the deltas state, and pass `openspec validate --all --strict`.
- [ ] 5.2 Pass the repository's format, static and behavior gates.
- [x] 5.3 Add the `CHANGELOG.md` entries under `Unreleased`.
- [ ] 5.4 Run the full proof on the final commit and land the change.
