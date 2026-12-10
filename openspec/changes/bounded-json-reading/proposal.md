## Why

The product reads JSON in fifteen places: the hook payload, the session files of Claude Code and
Codex, Hermes's store, the record's head and ledger lines, the trust files, the scanner's report
and the installation manifests. Until now only the interpreter's own stack limit decided what
"nested too deep to parse" meant, and that limit moved between interpreters in the declared
range: Python 3.14.10 parses about 57,800 nested arrays and 3.14.11 about 116,200. Past the limit
the parse is refused and the code stops or counts the record as unreadable, as the specs say; under
3.14.11 the same content is read, so a record that says nothing like what the product expects is
taken as ordinary content. The bound the product promises must belong to the product, not to the
interpreter it runs on.

## What Changes

- Add one reader for JSON text, and one fixed depth limit it enforces, before the parser runs.
- Route every JSON read in the product through it, so a record nested deeper than the limit is
  refused the same way on every supported interpreter.
- Keep every existing caller's behaviour: what each caller does with an unparsable record stays
  what its spec already states.

## Capabilities

### New Capabilities

- `reading`: one bounded JSON read, and the limit it enforces, shared by every part of the product.

### Modified Capabilities

None. The `delivery` and `extraction` specs state what their callers do with a record nested too
deep to parse, and the `record` and `install` specs state what theirs do with text that cannot be
parsed, which a depth refusal is; this change makes those states reachable on every supported
interpreter.

## Impact

One new module, and a one-line change at each of the fifteen parse sites.
No dependency, no format change, no release. A payload or record between the new limit and the old
interpreter limit, which 3.14.11 read and 3.14.10 refused, is now refused on both; nothing a client
has been observed to write comes near the limit.
