## 1. Lookup

- [ ] 1.1 In `record/registry.py`, give the unknown-name `RecordFault` its status fix and add
      `in_force_records(home)` returning the records in force today.
- [ ] 1.2 In `record/destinations.py`, resolve the name through `in_force` and the unnamed
      listing through `in_force_records`, refusing with `screen.refuse_fault`; remove the
      local `records` call, filtering and `Problem` blocks.

## 2. Tests

- [ ] 2.1 Add tests: destination and item commands refuse an unknown or expired record with
      the same title and fix; `destination list` without `--record` lists only records in
      force.

## 3. Verification

- [ ] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
