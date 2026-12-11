Every command here is light.

## 1. The corrected line

- [x] 1.1 In `src/symphron/cli.py`, print a record's fault only when it holds one, and otherwise its
      item count, its expiry and the body's current hash. Done when `install --check` on a machine
      with a healthy record prints those three and not an empty value.
- [x] 1.2 In `tests/test_install.py`, hold the printed line to the item count, the expiry and no
      empty value for a healthy record, and keep the faulted record's line as it is. Done when the
      new test fails before the change and passes after it.

## 2. Check

- [x] 2.1 Run the suite, the static check, `openspec validate --all --strict` and the lane's format
      check on the lane's head. Done when each reports pass.
