## Context

Symphron reads JSON from several private, changing sources: the hook payload of each agent, session
records, its own ledgers' head and lines, trust files, a scanner's report, installation manifests.
Each site calls the interpreter's parser directly, so the only bound on nesting is the stack the
interpreter happens to have. Within the declared range that bound moved: 3.14.10 parses about
57,800 nested arrays, 3.14.11 about 116,200. A record past the limit has always been refused; with a
deeper stack the same record is read. The proposal states the need; the `reading` spec states the
obligation.

## Goals / Non-Goals

**Goals:** one declared limit, one reader, every parse site on it; the same answer on every
supported interpreter; each caller's existing handling unchanged.

**Non-Goals:** a size or byte limit (a large record is not the same problem as a deep one); a
streaming or partial parser; a change to any client format; a change to what a caller does with a
refusal.

## Decisions

- **The limit is 512 levels of nested arrays and objects.** A client payload observed so far nests
  a few dozen levels; 512 leaves an order of magnitude of headroom and sits far below both
  interpreters' stack limits, so the answer does not depend on the interpreter. The constant lives
  in the reading module alone.
- **The reader scans for depth, then hands the text to the parser.** Counting means walking the
  characters once and skipping string contents and escapes; it stops at the first level past the
  limit, so a hundred thousand brackets cost only the prefix scanned. The parser is still the one
  that judges the text, and the value it returns is returned unchanged.
- **A refusal is an exception the existing callers already catch.** The reader raises one class
  derived from both `ValueError` and `RecursionError`: every site today catches at least one of
  those for "not parseable", so no site needs a new branch to refuse it and none is left unguarded
  by omission. A site that catches only `ValueError` now refuses a text deeper than the old
  interpreter limit instead of letting `RecursionError` escape, which is the state its spec
  already gives that text. The class's docstring says why it derives from both.
- **Fourteen of the fifteen sites change one call; the fifteenth changes to reading the stream first.**
  `json.load(sys.stdin)` reads a stream, so the reader's `load` reads the stream and passes its
  text to the same read. Decoding remains where it already is for bytes sources.
- **Surveyed first** (`tool-survey`, 2026-12-10): the local skills, the skills market and the
  agent-native CLI catalogue hold nothing that bounds JSON nesting for a standard-library Python
  package. The usual answer in the wider ecosystem is to raise the interpreter's recursion limit
  before parsing, which moves the bound instead of fixing it and is the defect being removed. The
  product has no dependencies, so one small module over the standard parser is the smaller part.

## Risks / Trade-offs

- **A record between 512 and the interpreter's limit is now refused on every interpreter.** No
  client has been observed to write one; the cost is that such a record is counted as unreadable
  rather than read, which is the behaviour the specs state for records nested too deep.
- **The scan walks each parsed text once more.** Measured here on 2026-12-10: 18.7 MB in 0.35 s,
  about 54 MB a second, which is twenty times the 0.017 s the parse took. It is linear in the
  text and stops at the first level past the limit; no client file observed comes near a
  megabyte.
- **Depth is counted on the text, before the parser.** A malformed text can be refused for depth
  before it would be refused for syntax; both are "cannot be parsed", and no caller distinguishes
  them.
