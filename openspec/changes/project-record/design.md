## Context

`record-format.md` sections 1 to 4: three layers (words, processed, presented); the body is Markdown the person may edit; the state is computed. `product-form-v3.md` 3.1 and the market comparison of 2026-11-20 (projection over budget: never drop rules and hard items, collapse before cutting, say how much was cut; practice from headcanon and aide-memoire).

## Goals / Non-Goals

**Goals:** read a record body by its grammar and keep each item's reading as a version in the readings ledger; count a quote as the person's words only where it is a verbatim part of a stored message; project the record for an agent within a character budget, with a basis column and a to-confirm column, never cutting the levels the conventions mark as never cut, and say in the header how much was shortened and cut.

**Non-Goals:** the person's one-page list; the team view; topic detection by working directory; installing the hook that shows the projection (delivery is a separate change); a stored cache of the projection.

## Decisions

- **The body grammar is the pilot list's grammar.** Two lists already use it on this host (the supply-chain session's and the ETHOS session's), so the projection replaces the pilot without a migration. Its labels (`Words`, `Reading`, `Relations`, `State`, `Context`) and levels live in `conventions.toml`.
- **The body is the source of readings; the ledger is derived.** On each run the latest `Reading` text of an item is compared with its latest stored version; a different text is stored as the next version, with the time it was first seen. The person or an agent edits the body; nobody edits the ledger.
- **A quote is the person's words only on evidence.** Each 「」 quote of an item's `Words` is looked up as a verbatim substring of a words-ledger entry whose source is own or control. A quote found nowhere is shown in "to confirm" as unverified, with the item. This is the product's 信 check at the point where agents read.
- **Columns follow the agreement state.** "Basis": verified quotes, and readings whose latest version is confirmed. "To confirm": readings in any other state, labelled with it, and unverified quotes. An item whose reading is corrected or void shows only its words.
- **The budget never cuts the never-cut levels.** Levels are kept in the conventions' order (by default open questions, decisions, constraints, goals, tasks, following the record's precedence); within a level, the body's order. Over budget, reading lines are dropped first, from the last kept level up; then items are cut, lowest level first and from the end; items of never-cut levels (by default questions and decisions) are never cut. Safety and credential boundaries are recorded as decisions or constraints in the pilot lists; marking them apart is left for a later change. The header gives the counts shortened and cut, says when the budget was exceeded, and points to the body.
- **Quotes are matched with whitespace runs collapsed.** A person's message may break a line where the body quotes it on one line; runs of whitespace on both sides compare as one space. No other normalization.

## Risks / Trade-offs

- A quote paraphrased by an agent fails verification and lands in "to confirm" → that is the intent; the item still shows.
- Substring matching on long words ledgers is linear per quote → bounded by the ledger of one person; measured on this host's ledger before acceptance.

## Answers to the independent review after the carry (2026-12-08)

One seat that had not seen the change read it on another model, on the carried tree. Its findings:

- **An item with no quoted words and a corrected or void reading showed no line at all.** The "no words recorded" line is now emitted whenever nothing else would show the item. Test: `test_an_item_with_no_words_and_a_corrected_reading_keeps_a_line`.
- **The body reader misread input it should refuse or read in full.** A byte-order mark, a heading indented up to three spaces, a heading inside a fenced code block, and a field continued on indented lines are read as Markdown reads them now, and a heading four or more spaces in is content. Tests in `tests/test_view_carry.py`.
- **The header counted a shortening that changed nothing, and counted a shortened item again when it was cut.** The shortening loop skips an item whose reading line is not shown, and an item that is cut is counted once, as cut. Tests: the two counting cases in `tests/test_view_carry.py`; the older over-budget case now expects `0 shortened, 1 cut` for exactly that reason.
- **A malformed words entry crashed with a bare `KeyError`.** Quote verification now checks the entry's text and record and stops with `StateFault`.
- **Large bodies were quadratic.** Lines are computed once per item and the size is summed, so shortening and cutting no longer re-render the whole projection per step; duplicate identifiers are found through a set.
- **A relation could not name an identifier of several letters.** The identifiers are `[A-Z]+-\d+` in the conventions now.
- **The gloss, which the agent writes, is printed beside a verified quote.** Decided: the spec allows it, the projection labels the item and the gloss in parentheses after the quotes, and the person reads the body for anything shortened. Not changed; a later round may drop it if the owner finds it confusing.
- **A one- or two-character quote verifies against almost any message.** Decided: the spec asks for a verbatim part, and shortening quotations further would hide what was said. Not changed.
