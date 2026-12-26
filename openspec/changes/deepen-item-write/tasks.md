## 1. Package and callers

- [x] 1.1 Create `record/item_write/` with `validate.py`, `transaction.py`, `commands.py` and
      the public `__init__.py`; move the existing code without changing behaviour.
- [x] 1.2 Remove `item_commands.py`, `item_import.py` and `item_fields.py`; update callers and
      the test imports and patch targets.

## 2. Tests

- [x] 2.1 Add transaction-seam tests for a failed body replacement after the items append and
      for a failed readings append; done when they pass through the item_write interface.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 3.2 Run the readiness proof on the committed head; done when it reports pass.
