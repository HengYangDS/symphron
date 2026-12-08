## Context

`record-format.md` 3.1 fixes the states (未复述, 待回应, 未反驳, 已确认, 已更正), the two kinds of evidence (a control answer; a typed confirmation) and what the program checks for each. Round 8 added the approval of hard-to-undo actions (3.1 "动作的批准").

## Goals / Non-Goals

**Goals:** compute, for every stored version of a reading, the agreement state the format fixes, from the words ledger, the question log and the readings ledger alone, with the evidence of each confirmation, correction and approval; carry the id of the call that asked a question through extraction so a control answer binds to the question it answered.

**Non-Goals:** a stored cache of the state; the five-turn rule for readings never shown; confirming origin-pending words of Codex and Hermes; the projection that shows the state to an agent.

## Decisions

- **State is computed, not stored.** `state(words, questions, readings)` returns, per version, the state and its evidence. The state side file the format allows is a cache of this result and is not built here; every check recomputes.
- **A control answer binds through the question log.** A form answer stored as words names its question text and the record of the answer; the question log holds that question with its entry and version. The answer confirms or corrects exactly that version, and only if it is later than the reading. Which options confirm and which reject is matched on the answer's text against `conventions.toml` (`confirm_answers`, `reject_answers`); any other answer is a correction, because a person who wrote something else meant something else.
- **A button answer binds the same way**, through the button question in the log; a reply that follows a reply text holding another question is marked "to verify" and binds nothing (round 8, amendment three).
- **A typed confirmation counts only in the narrow case**: the person's own words (`source` own), the first person message after an assistant record that restated exactly one version, and text matching a confirmation phrase in the conventions. Anything else is not recorded as confirmation; the format says so and keeps it pending.
- **Turns are counted in person messages.** "Not contradicted" is shown when five or more of the person's messages came after the restatement without an answer to it. The number is data.
- **A later answer to an older version does not move the newer one**, because evidence is bound to a version and a newer version starts from 未复述.
- **Approval is a separate record.** A reading that authorizes a hard-to-undo action keeps `approval: not granted` until a question naming that action (`[A:<entry> v<n>]` marker) was answered with an approval. Confirmation never implies approval.

## Risks / Trade-offs

- Matching answer texts to "confirm" is a list in data; a new wording falls to "correction", the safe side.
- The typed path is deliberately narrow and will miss confirmations a person meant; they stay pending, visible, and are asked again.

## Answers to the independent review of the carried change (2026-12-08)

One seat that had not seen the change read it on another model. Its findings, and where each is answered:

- **"Not contradicted" counted messages that are not the person's, from any session.** The count now takes only entries whose source is the person's own words, in the agent and session the restatement was shown in. Tests: the two "do not make it not contradicted" cases in `tests/test_state_carry.py`.
- **"Not contradicted" stood after the version was shown again.** The anchor is now the latest showing of a version, so a fresh unanswered restatement returns the state to awaiting an answer. Test: `test_a_second_showing_starts_the_count_again`.
- **A time without a zone escaped as a bare `TypeError`.** `_moment` refuses it with `StateFault`. Test: `test_a_time_without_a_zone_stops_the_computation`.
- **A restatement bound by its marker alone.** A restatement now binds a version only when its text holds that version's text, whitespace collapsed. Test: `test_a_restatement_that_does_not_hold_the_version_text_binds_nothing`.
- **Two messages of the person at one moment still confirmed.** A typed confirmation sharing its moment with another of the person's messages in the same session confirms nothing. Test: `test_two_person_messages_at_one_moment_confirm_nothing`.
- **A version stored twice silently took the later text.** A repeated (entry, version) stops the computation with `StateFault`. Test: `test_a_version_stored_twice_stops_the_computation`.
- **Task 1.3 claimed fixes and a test count this tree does not hold.** Task 1.3 now states what the carry keeps and what the draft's later commits held; the review's cases above are the ones this tree proves. The fixes it named are present and tested here, 240 tests.
- **Four guards no test would catch.** Tests now cover the two-questions case (`to_verify`), a prose question in the typed answer's turn, an approval question naming a version that authorises no action, and a confirmed version after a later answer (`test_state_carry.py`).
