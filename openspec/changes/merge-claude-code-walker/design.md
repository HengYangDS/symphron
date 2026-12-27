## Context

`ClaudeCodeWords` (extract.py) and `ClaudeCodeQuestions` (questions.py) parse one stream of
Claude Code records with duplicated criteria-derived rules and separate state. The full read
and incremental read feed them through two different compositions.

## Goals / Non-Goals

**Goals:** one record-level walker with one duplicate-record rule and one state blob;
existing behaviour, error text and cursor semantics unchanged; callers cross the walker only.

**Non-Goals:** no change to Codex or Hermes extraction; no new criterion or spec change; no
change to how the delivery store consumes `SessionRead`.

## Decisions

- **Module and interface:** `extraction/claude_code.py` defines `ClaudeCodeRecord(result, log,
  state=None)` with `feed(record)`, `finish()` and `state()`. The words and questions readers
  become private collaborators of the walker; the old classes are removed.
- **Single dedupe rule:** the walker keeps one `seen` map keyed by
  `sha256([type, uuid, timestamp])` with one signature over the record's contribution to both
  readers. A record judged before with the same signature is left out everywhere; a different
  signature raises `UnknownFormat` once.
- **Single state and cursor:** `ClaudeCodeRecord.state()` returns one dict; `Cursor` stores it
  under `state` and has one legacy replay path (`replay` marks a rebuild in progress and
  `progress` its position). A cursor written by an older version (with `words`/`questions`
  and no `state`) is treated as legacy: lines before its boundary are replayed to rebuild the
  marks without returning stored rows, then the cursor is written in the new shape.
- **Public entry points:** `extract_claude_code` constructs the walker over an `Extraction`;
  `read_claude_code_questions` constructs it over a `QuestionLog` and calls `finish()`;
  `read_claude_code` constructs it over both and drives the incremental cursor.

## Risks / Trade-offs

- Old persisted cursors change shape; the legacy replay path is the only compatibility
  mechanism and is covered by a test with an old-format cursor.
- The combined signature must include what both readers already used, or a rewritten record
  could pass unnoticed; the walker tests pin the two cases separately.
