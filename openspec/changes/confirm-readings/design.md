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
