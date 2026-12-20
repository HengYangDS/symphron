# Design

## Context

The agreement state is computed in `record/state.py` from three ledgers: `words.jsonl`,
`questions.jsonl` and `readings.jsonl`. A restatement is logged by `extraction/questions.py` with
its text and, when the text carries a marker `[<ID> v<N>]`, the entry and version it names; a
restatement without a marker is logged with no entry and no version. `compute` binds a shown row
only when it has an entry and a version, that version exists, was written strictly before the
restatement, and for a restatement its text holds the version's text. `view.project` then shows
an item whose identifier no marker can name as "cannot be confirmed: no marker names …". The
approved product design (§6.4, §7) replaces the marker as the way a new restatement binds: the
restatement's text names the reading.

## Goals / Non-Goals

**Goals:**

- Bind an unmarked restatement by its text to the one entry whose latest reading version, written
  before the restatement, has that text.
- Bind nothing when the text fits two or more entries' latest readings, and list the restatement
  as unresolved with those entries.
- Keep the marker form readable with the meaning it had.
- Report unresolved restatements in `record status`.
- State the restatement convention without a marker in both guides and use it in the cases.

**Non-Goals:**

- Generating the `install --reply-form` block from `conventions.toml`; the option still writes a
  file the person supplies. Whether the product writes that block itself is decided separately.
- Binding questions by text; a question still names its version with a marker.
- Binding to an older version of an entry whose latest version has a different text.
- Changing the question log, readings ledger or words ledger format, or re-writing existing rows.

## Decisions

**What text is compared.** A restatement's logged text is the whole piece, including the
restatement phrase ("我这样理解" or "I read this as") and the colon the writer put after it. The
body is the piece with one leading restatement phrase removed, then leading whitespace and one
colon (`:` or `：`) with surrounding whitespace removed, then `collapse` applied — the same
whitespace folding the marked-restatement text check already uses. The reading's text is
`collapse`d too. Case is not folded: the convention says the reading is written as it stands in
the record.

**Which version of an entry is compared.** Only an entry's latest version written strictly before
the restatement's time. A restatement made before a later version was written still names the
version in force when it was written. If no version of an entry was written before it, the entry
is not a candidate.

**One match, several matches, none.** One entry's latest version with that text binds the
restatement to `(entry, version)`. Two or more entries bind nothing: the restatement is recorded
as unresolved with its message id, its text and the sorted entries it fits. No match binds
nothing and is not unresolved — a restatement of words that are not a stored reading is ordinary
text.

**Where unresolved restatements live.** `compute` returns a `dict` subclass, `States`, with an
`unresolved` attribute: a tuple of `Unresolved(message_id, text, entries)` in question-log order.
Existing callers use it as the mapping it is. Both names are exported from `symphron.record`.

**How a restatement's text is logged.** In a reply text line, the text from the first restatement
phrase to the end of the line is one restatement; the text before the phrase on that line is read
as questions. The reading stays whole when it holds another restatement phrase or a question
mark. A restatement names only a marker right after its phrase or at its end; a marker elsewhere
in its text is the reading's own text. Extraction is the owner of this grammar: the text logged
is the key `compute` compares.

**Marked rows are unchanged.** A row with an entry and a version binds by the marker, under the
existing rules (the version exists, was written before, and the restatement's text holds the
version's text). A marker with two or more versions still names none. A row carrying only one of
the two fields is marked, binds to nothing, and does not fall back to its text.

**Typed confirmation.** The confirming or rejecting message right after a turn's restatements
binds the version those restatements bound. The check compares the bound versions of the turn's
restatements (one key, none unbound) instead of the rows' entry and version fields. A typed
rejection blocks promotion when the latest restatement of the turn is the version's latest, even
when the turn restated that version more than once.

**Projection.** `view.project` shows the computed state for every item. The special "cannot be
confirmed: no marker names …" status and the `nameable` check are removed; an item identifier
outside the marker's form is still read by the body grammar, and its reading shows its state.

**Status.** `record status` computes the agreement state for the record and adds an `unresolved`
list to its report: each item's message id, text and entries. When the state cannot be computed
(a damaged ledger or a malformed entry), the report carries `{"fault": "..."}` in its place, as
destination counts do, and the status line names the fault.

## Alternatives considered

- **Normalise by removing the phrase anywhere in the text.** A restatement phrase can appear in
  the reading itself; stripping only a leading phrase keeps the body intact.
- **Match any version, not only the latest.** A reading's text can repeat across versions (a
  re-read with the same words); binding to an older one would report a state for a version that is
  no longer in force. The latest version before the restatement is the one the writer read.
- **Treat a text that fits two entries as binding both.** That would mark two readings awaiting an
  answer from one sentence; the design asks for neither to bind and the person to see both.

## Risks / Trade-offs

- **A reading restated in different words no longer binds.** Only the exact reading text, with
  whitespace collapsed, binds; an agent that paraphrases gets no awaiting-answer state. This is
  what the design asks for, and the convention text says to write the reading as it stands.
- **Two items with the same latest reading leave both unbound.** The person sees the restatement
  listed as unresolved in `record status` and can restate each with a marker. The alternative —
  binding both — would put two readings in awaiting answer from one sentence.
- **Two phrase-led restatements on one line are logged as one.** A line whose first phrase-led
  restatement is followed by another phrase-led restatement on the same line is one restatement
  whose text holds both, so it binds to nothing; the convention already asks for one restatement
  per message, and separate lines still log separately.
- **Unmarked rows already logged gain a binding.** Rows logged before this change with no marker
  now bind when their text matches a reading; the state of those versions changes on the next
  computation. No ledger row is rewritten, and a row with a marker keeps its marker binding.
