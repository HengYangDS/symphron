Every command here is light.

## 1. The failing tests

- [x] 1.1 In `tests/test_items_ledger.py`, hold that an item whose fields are held out of label
      order renders `Words`, `Reading`, `Relations`, `Applies to`, then the other labels in label
      order. Done when the test fails on the current `_field_lines` for that reason.
- [x] 1.2 In `tests/test_item_commands.py`, hold that after `record import` of a body whose
      fields are out of label order the body equals `render(load(ledgers), latest_texts(ledgers))`,
      and that an `item change` adding an early-sorting label leaves the body equal to that
      render. Done when both fail on the current code.

## 2. The fix

- [x] 2.1 In `src/symphron/record/items.py`, `_field_lines` writes the other labels in label
      order. Done when 1.1 and 1.2 pass and the suite passes.

## 3. Check

- [x] 3.1 Run the suite and `openspec validate --all --strict` on the lane's head. Done when both
      report pass.
