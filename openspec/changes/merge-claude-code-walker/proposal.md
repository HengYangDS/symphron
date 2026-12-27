## Why

The words reader (`ClaudeCodeWords` in `extract.py`) and the question log reader
(`ClaudeCodeQuestions` in `questions.py`) both interpret the same Claude Code session record.
Each derives the reminder regex, control table, unshown flags and models, and refused markers
from the criteria, keeps its own `seen` map with a different key and content signature, and
implements its own record-level rules. `read_claude_code` decides which reader sees a record
by asking the words reader whether it already judged it, and `read_claude_code_questions`
assembles the same pair only for tests.

## What Changes

- One new module `extraction/claude_code.py` defines `ClaudeCodeRecord`, the record walker: it
  owns record identity, the single duplicate-record rule, the reminder and control parsing,
  the cross-record state (`seen`, `asked`, `asked_questions`, `offered`, `held`) and
  `finish()`, and drives private words and questions readers internally.
- `extract_claude_code`, `read_claude_code_questions` and `read_claude_code` all run through
  the walker; `read_claude_code_questions` stays a thin public wrapper over it.
- `Cursor` carries one `state` instead of separate `words` and `questions` states and one
  legacy replay path. An old cursor without `state` is rebuilt once by replaying the lines
  before its boundary without returning stored rows, and rewritten in the new shape.
- The duplicate rule uses one key over `[type, uuid, timestamp]` and one signature over the
  record's contribution to both readers; the same record seen again with another content
  raises `UnknownFormat` once.
- Observable behaviour, error text and cursor semantics do not change. Codex and Hermes
  extractors are untouched.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/extraction/claude_code.py`, `extract.py`, `questions.py`, `incremental.py`,
`extraction/__init__.py`, `delivery/sources.py`, and the extraction tests that read cursor
state.
