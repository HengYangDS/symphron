## Context

`compute` reads three ledgers and binds each answer — a control reply or a typed message — to one
version of a reading. An independent review (12-13, a session that had not seen the code) read
`state.py` whole, ran the suite, and measured the duplicate check at 1000 and 4000 versions. Eleven
findings came back. This Change answers each one, in code or here.

## Goals / Non-Goals

**Goals:** one rule per question — which answer decides, what counts as a confirming answer, which
control's answer needs the guard; a store that cannot write what the computation then refuses; a
body reader that sees the fields the live list uses.

**Non-Goals:** the real control names of Hermes and Codex beyond what the criteria files already
state; the marker's grammar; the body's policy for labels outside its grammar; `registry.py`,
`install/` and `check.py`, which the review did not read.

## Decisions

### 1. The latest answer to a version decides (review 2)

The control pass runs before the typed pass, and the typed pass skips a version already in a final
state (`state.py:361`). A typed confirmation after a control rejection is therefore dropped: the
person's later word loses to the earlier click. The state is computed from evidence, and the answer
that speaks last is the person's latest, so both passes record candidates and one resolution takes
the latest moment. Two answers to one version at the same moment that disagree stop the computation:
their order cannot be shown, and the format does not guess.

This lets a later answer confirm a version that was void. The spec's "is void and is not confirmed"
is read as "that answer does not confirm it", not "no later answer can"; the delta says so.

### 2. One table, one classifier, the whole answer (review 4, 5)

`confirm_answers` and `typed_confirm_phrases` listed the same answers with different members
("Agree" against "Agreed", "是的" in one list only), so one text confirmed through a channel and
corrected through the other. They become one list. Matching is on the whole answer after trimming,
collapsing whitespace and dropping trailing sentence punctuation, so "认可这一版。" confirms. A phrase
that runs on in words — "同意，但第三句要改" — no longer confirms; `"对，"` cannot be a whole answer and
is removed.

The cost is real and accepted: a confirmation that continues in prose ("认可，按这个做") is not
counted; the reading stays pending and the projection shows it again. Counting a correction as a
confirmation is the error that puts a wrong basis in front of an agent, so the format errs toward
pending. One existing test confirmed through "认可，按这个做"; it now confirms through "认可".

The accepted rule for a typed confirmation that shares its moment with another of the person's own
messages stays: it confirms nothing, because which came first cannot be shown. The pilot ledgers hold
such moments (five on 12-13), so stopping there would stop those records for good. The new stop applies
only where two answers both bind one version at its latest moment and disagree — two answers of one
form, for instance.

### 3. The guard belongs to choice controls; the criteria say which (review 1)

`state.py:281` exempts the literal `AskUserQuestion` from the "another question in the turn" guard.
The criteria already carry the fact: `[[control]] shape = "form"` (Claude Code's AskUserQuestion,
Hermes's clarify) and `[question_reply] shape = "form"` (Codex). An answer of a form record is bound
by the record's own question field, so the guard does not apply. An answer of a choice control is
one label, and a prose question elsewhere in the reply makes its attribution doubtful. The
computation reads `record.form_controls()` — the function `word_key` already uses — and a control
the criteria do not name is treated as a choice control. That keeps today's behaviour for `wrap_up`
and gives a Hermes `clarify` answer the binding its criteria state.

### 4. A control reply without its question or control name stops (review 6)

`state.py:262` skips such a reply silently: an answer of the person's that the computation does not
understand disappears. Unknown structure stops the run in this repository, so it raises `StateFault`
naming the record. An empty question is a known shape — buttons offered without an ask — and binds
nothing; only a missing or non-text field stops.

### 5. A question naming more than one version binds none (review 7)

The existing check stops when a question's fields name a version its text does not name. The reverse
— two versions in the text, one in the fields — passed, and the field's version was confirmed. A
question that names two versions does not ask about one, so its answer binds nothing and is reported
to verify on each stored version the text names.

### 6. The store checks what the computation checks (review 8)

`reading_entry` checked the version and the text; `compute` then requires a time with a zone, a
quotes list and an identifier, so `store_readings` could write a line the computation refuses — into
an append-only ledger that never changes. One check serves both. The identifier is what a heading
holds, a run without whitespace, and not the marker's narrower form: see 7.

### 7. The body reads the bold field form; an identifier no marker can name is said (review 9)

The live pilot list writes `- **Reading（推断，很可能；未确认）** — …`, and the reader only knew
`- Reading: …`, so those readings were invisible and never stored (twelve in one list on 12-13). The
label may carry a qualifier in parentheses, and the value follows an em dash or a colon. A line that
opens with a bold grammar label in any other form stops the read, rather than leaving the field
unseen.

The review asked that a heading identifier be held to `item_id`, the only form a marker can name.
The first draft of this Change refused such a heading. The second pilot list has two (281 items,
read 12-13), and its readings ledger already stores a reading of each, so refusing would stop that record
on every prompt, through a change in another component. An identifier outside the marker's form is
therefore read, and the projection says what it costs: `- <id> reading (cannot be confirmed: no
marker names <id>): …`. Widening the marker is left out: it changes the record format that every
extractor reads.

### 8. The `State` field is prose and is not compared with the heading (review 9, second part)

The review saw two representations of one fact and no check that they agree. The live list shows why
a grammatical check cannot work: four of its items whose heading says `replaced` or `done` open their
`State` field with another word and then narrate the change (read 12-13). The leading word is
history, not state. The heading is the state — the projection and the agent hook both read
it — and the field is free prose. No check is added; the risk the review named stays with the
person's own writing, which is the record's authority.

### 9. A wrap between two Chinese characters is not a space (review 3)

`collapse` turns every whitespace run into one space, so a restatement wrapped after "记得" and
continued with "做完" held "记得 做完" and matched no stored reading. The collapse joins with nothing
when both sides are Han, kana, bopomofo or CJK punctuation, and with one space otherwise (Hangul and
fullwidth Latin keep the space). One function serves the quote check and the restatement match,
instead of copies in each module. The body keeps a wrapped field as written, joined with one space,
so a stored reading keeps its hash; both sides of every comparison go through `collapse`.

### 10. One conventions read (review 10)

The conventions were parsed several times per projection, because `state.py`, `view.py`,
`record.py` (twice) and the hook each read the file again. One cached `conventions()` in the
extraction layer, the lowest the record and the hook both import, serves them all: the conventions
ship inside the installed package and change only with an install, which starts new hook processes.
`install/` reads them once at import and is left as it is (a non-goal).

### 11. No rescan per row (review 11)

The duplicate check compared every stored version with all earlier ones (the review measured 0.48 s
at 4000 versions); the same-moment check scanned every message for each typed message; the turn
window scanned both ledgers for each answer. A running set and per-(agent, session) index lists
replace them. Done when 16000 versions compute in under two seconds on this host (the old code took
11.35 s) and the pilot ledgers compute the same states as before.

## Independent review of this Change (12-13)

A reviewer that had not seen the Change read the whole commit and ran the suite on a copy. It found
no defect in `compute` and traced the new index windows against the old comparisons. Its findings
and their answers:

- A wrapped reading was collapsed before it was stored, so a reading wrapped between two CJK
  characters would get a new version after the upgrade. Answered in 9: the body keeps the text.
- The CJK range took in Hangul compatibility jamo and fullwidth Latin, and missed Han extension B.
  Answered in 9: the range is narrowed and tested.
- A bold grammar label in another form (`- **Words:** …`) fell through and was ignored. Answered in
  7: such a line stops the read.
- A control reply with an empty question would stop the record. Answered in 4: it binds nothing.
- No test kept answers of two sessions apart. A test now does.

## Risks / Trade-offs

- The latest-wins rule changes a computed state where two answers bind one version; the ledgers do
  not change, and the evidence names the winning answer.
- Whole-answer matching loses confirmations that continue in prose, and shows the version again
  instead of recording a wrong basis.
- An AskUserQuestion answer now carries the guard when the reply also asks a prose question. That is
  what the spec's scenario says for a button answer; it is a change for live Claude sessions.
- The bold field form makes the bold readings of the live list visible; the projection grows and
  those readings are stored as version 1 at the next run.
- A reading whose identifier no marker can name is never confirmed; the projection says so instead of
  stopping the record.
