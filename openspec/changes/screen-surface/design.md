# Design

## Context

See proposal.md for why. The constraints that shape the approach:

- The Screen Surface standard (`product-design-contract`, anchor `screen-surface`) states the
  human frame, the JSON document, the log form and the `[screen].modules` declaration. ETHOS's
  paradigm scan at `2dca279f2` matches, after blanking comments and strings: `print(` without
  `file=`, `sys.stdout.(buffer.)?write(`, `print(..., file=sys.stderr)`,
  `sys.stderr.(buffer.)?write(`, and `print(...json.dumps(` or `sys.stdout.write(...json.dumps(`
  without `indent`. It reports a stdout/stderr match outside the declared modules as
  `screen-output` / `structured-logging`, and a compact JSON match in any file.
- The pinned ETHOS (0.2.0-beta.15) rejects a `[screen]` section in `.ethos/profile.toml`
  (`extra_forbidden:screen`, reported as `repository_profile_invalid`), so no module can be
  declared yet. Writing through a stream the caller passes (`out.write(...)`) matches none of the
  scan's patterns, so a scan on the lane reports zero gaps once every screen write goes through
  the presentation module.
- The reference program aigw-cli (`internal/terminal`) passes the output stream and width into a
  renderer, separates the document writer from the frame renderer, and configures one logger that
  picks a text or JSON handler by whether the stream is a terminal.

## Goals / Non-Goals

**Goals:**

- One package, `src/symphron/screen/`, owns every write to standard output and standard error and
  the logger configuration; every command hands it a result value.
- Both renderings of a result come from that one value; the two renderings never disagree on a
  fact or an exit status.
- The human frame is readable at a glance for a person at a terminal and unchanged (no escapes, no
  wrapping) when piped; the JSON document is stable for a program.
- Every refusal is a problem with title, evidence, impact and fix, in both renderings.
- The paradigm scan at `2dca279f2` reports 0 `screen-output` and 0 `structured-logging` gaps.

**Non-Goals:**

- Adding `[screen].modules` to `.ethos/profile.toml`; blocked by the pinned ETHOS, left to a
  follow-up once a release accepts the section.
- Adding diagnostic log records where the product has none today; this change configures the
  logger and its formatters, and a command logs when it has something to diagnose.
- Changing any stored format (record, ledger, destinations, session state), any hook protocol key,
  or any command's facts.
- A schema for the hook protocol objects: the client owns those keys.

## Decisions

### One presentation package as a capability package

`src/symphron/screen/` is a new capability package with `__all__` in its `__init__.py`, and the
`structure` spec and `tests/test_package_shape.py` add `screen` to the capability packages. Its
surface stays small: a `Problem` (title, evidence, impact, fix), a `Field` (label, value, optional
detail lines), a `Result` (command, state, reasons, fields, next, problem, and the command's
document keys in order), `emit` to render and write a result on the given streams, `emit_hook` for
the client protocol object, and `configure_logging` / `logger`.

Alternative considered: the minimal repair (dmgr's Change) that only replaces the raw writes with
the existing `_write` helper and leaves every command formatting its own lines and JSON. Rejected:
it leaves the frame, the document header, the refusal shape and the logger outside any single
owner, which is what the standard asks for; the gaps would close only in the scan, not in the
product.

### Streams are passed in; the module never names `sys.stdout` or `sys.stderr` for writing

`emit(result, out=sys.stdout, err=sys.stderr, ...)` and `configure_logging(err)` receive the
streams from `cli.main`. The module writes text to the stream's `buffer` as UTF-8 when it has one
(as `_write` does today) and falls back to the text stream otherwise. This keeps tests on
`io.StringIO` and fake terminals, and keeps the source free of the scan's raw-write patterns
while `[screen]` cannot be declared. The scan still reports any future direct write elsewhere.

### One result value, two renderings

A result's state is one of `ok` (the command did what was asked), `waiting` (the result waits on
a person: an install plan not applied, a check with something to fix) or `refused` (the command
did not do what was asked). Exit status is 0 for `ok` and `waiting`, 2 for a usage refusal and 1
for a fault refusal. Both renderings carry the same facts; the document adds structure.

The JSON document is one object on standard output: `schema_version` (integer 1), `ok` (boolean),
`command`, then the command's own keys in declared order, or `problem` for a refusal. It is
written with `indent=2`, `ensure_ascii=False` and one trailing newline. `install --json` keeps its
current report keys after the header, so a reader that already read `agents` or `records` keeps
reading them. Alternative considered: a closed string verdict instead of `ok`; symphron declares
none today, and the standard's default is the boolean.

The hook commands write the client's protocol object (`context` for Hermes, `hookSpecificOutput`
for Claude Code and Codex) through the same module, two-space indented with one trailing newline.
It carries no `schema_version` or `ok`, because the client's schema owns its keys. Alternative
considered: wrapping the hook output in a symphron document; rejected, the client would not find
its key.

### Human frame

The first line is `<command>: <state>`, where the command is the name the usage prints
(`symphron install`, `symphron record status`, `symphron destination list`, `symphron item add`).
`symphron --version` and `symphron convention` are text results and keep their text on standard
output; with `--json` they write a document carrying the same fact (`version`, `text`). Then one
line per reason, then labelled fields in one
label column, then the `next` command or, for a refusal, the problem: its title as the reason
line followed by `evidence`, `impact` and `fix` fields. A `waiting` result names the action in
`next`.

Layout: the label column is the widest label plus two spaces; values wrap only when the stream is
a terminal, to the display width taken from the terminal size, then `COLUMNS`, then 80 columns,
counting East Asian wide and fullwidth characters (`unicodedata.east_asian_width` in `W`, `F`) as
two cells, with continuation lines aligned to the value column. When the label column leaves
fewer than 20 cells for values, each label sits on its own line above its value. Output that is
not a terminal has no ANSI escape and no line is wrapped or cut. Colour is applied only to the
state word, and only when the stream is a terminal, `NO_COLOR` is unset and `TERM` is not
`dumb`.

Alternative considered: aigw-cli's title rule line and status symbols; rejected as decoration the
standard does not ask for and symphron's short frames do not need. Alternative considered: a
fixed 21-column label like aigw-cli's `Rows`; rejected, symphron's labels are short and a computed
column keeps the frame tight.

### Refusals on standard output

Both renderings of a refusal are results, so both go to standard output with a non-zero exit
status; standard error carries only logs. Without `--json` a person sees the frame; with `--json`
a program sees the document. This moves today's `print(..., file=sys.stderr)` refusal text to
standard output, which is the breaking part for a script that captured standard error. Each
refusal site supplies its own problem: usage refusals state the offending argument and the correct
usage with impact "nothing changed"; fault refusals state what the fault left unchanged or what
state remains, never claiming nothing changed when the fault came after a write.

### Logger configured once

`configure_logging(err, level=logging.INFO)` attaches one handler to the `symphron` logger, on
the bound standard error stream, and does not propagate to the root logger. The handler's
formatter writes a human-readable line (`<level> <message> <key>=<value>...`) when standard error
is a terminal and one JSON object per line (`level`, `logger`, `message`, then the record's
attributes) otherwise; `LOG_FORMAT=human` or `json` overrides the choice, and any other value is
ignored. `level` is `info` by default and `debug` is set by the caller. A record never carries a
secret value and a result is never logged.

### `[screen].modules` waits for a release that accepts it

The package is the only screen writer, so the follow-up change adds one line to
`.ethos/profile.toml` (`[screen]` with `modules = ["src/symphron/screen/"]`) once a released ETHOS
accepts the section and the mise pin is raised. Until then the shape test is the local guard that
keeps raw writes out of other modules.

## Risks / Trade-offs

- [Human output text changes and refusals move to standard output] → Exit status still tells
  success from failure; both guides say machine consumers read `--json`; the tests that pinned the
  old text are updated to the new frames.
- [Display-width layout is new code] → Kept in the screen package with focused tests for wide
  characters, narrow terminals and piped output; standard library only.
- [A terminal's width is unknown when the stream has no file descriptor] → fall back to `COLUMNS`,
  then 80, and inject the width in tests.
- [A future module writes the screen directly while `[screen]` is undeclared] → the shape test
  fails before the paradigm scan does; the scan stays at zero gaps on the lane.
- [Hook output gains indentation] → JSON whitespace is insignificant to the clients; keys are
  unchanged.

## Migration Plan

One Change; nothing is persisted in a new format and no data is migrated. Rolling back means
reverting the Change's commits. The `[screen]` declaration follows in its own Change after an ETHOS
release accepts it.
