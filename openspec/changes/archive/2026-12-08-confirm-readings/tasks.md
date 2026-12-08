## 1. Readings and state

- [x] 1.1 Write failing tests for every scenario of the spec delta, on invented ledgers; done when each fails because the module is missing.
- [x] 1.2 Add the readings ledger and `state.py`; done when the whole suite passes.
- [x] 1.3 Have an independent seat on another model look for a reading shown as confirmed without evidence, one round decided in advance; fix each finding test-first. (Draft round 2026-11-21 00:13–00:22: six findings, fixed in the draft's own commits; the carry keeps those fixes and its tests.) (2026-11-21 00:13–00:22: six findings, all real — times compared as strings and ties accepted; an answer bound to the wrong one of two same questions; a prose question in an earlier record of the turn missed; typed confirmations bound across records, to an unstored version, or by a phrase that runs into another word; an approval read from a question naming two things or asked before the version; cancel taken as a correction, a pending-origin or wrong-hash answer accepted, malformed entries crashing. Fixed with parsed times and strict order, the asking call id carried on answers and questions, the whole turn checked, a boundary on phrases, unique approval markers, and a StateFault for any entry that cannot be read safely; 190 tests.)

## 2. Close

- [x] 2.0 A second independent seat that had not seen the carried change read it on 2026-12-08; its eight findings are fixed test-first or stated in the design, and the task above is corrected to what this tree holds. (240 tests.)
- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`. (Ran 2026-12-08: `openspec validate --all --strict` passed, 6 of 6; the archive follows in the same lane.)
