## Why

The independent review of `close-eighth-audit-review-notes` (c32e297..feef00d) found no
Critical or Important issue, and left two Minor findings: the install entry-name redirection
still misses `>&` with a separate target (`program(">& /tmp/log curl")` names `log`), and the
redaction matcher still spends seconds on a long same-character run carrying several marks
separated by one-character literals; its private helper would also raise on adjacent
wildcards it never receives from `_tokens`.

## What Changes

- `install/entry_name.py`: treat a separate target after `>&` and `<&` as part of the
  redirection, with tests for `>& /tmp/log curl` and `2>& 1 curl`.
- `record/redact.py`: prune the search when the two patterns' fixed first or last literals
  cannot both bound a common text, normalize adjacent wildcards inside `_compatible`, and add
  a long repeated-run test.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`src/symphron/{install/entry_name.py,record/redact.py}` and tests under `tests/`, within each
file's 500-code-line limit.
