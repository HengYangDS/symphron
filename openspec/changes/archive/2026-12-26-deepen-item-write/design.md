## Context

Six commands, adopt, render_body and start write items, body and declared hash through helpers
that are split across three modules and imported privately in both directions. The fourth and
fifth audits touched these helpers repeatedly.

## Goals / Non-Goals

**Goals:** one item-write module with one public interface; all transaction and validation
invariants behind it; existing behaviour unchanged; tests cross the same interface.

**Non-Goals:** no behaviour or message change, no new production fault-injection seam, no new
public names in `record/__init__.py`, no glossary or parallel authority.

## Decisions

- **Package layout:** `item_write/__init__.py` re-exports the public functions; `validate.py`
  holds writer, field, identifier, choice, defect and reading checks; `transaction.py` holds the
  lock, guard, staging, appends, body replacement, declared note, roll-forward and adopt backup
  and rollback; `commands.py` holds the per-action functions.
- **Interface:** the action-named functions stay; no generic `write(change)` is exposed.
- **Tests:** existing tests keep their cases; only imports of the removed modules and patch
  targets move to the owning submodule. New tests cover failures at the transaction seam.

## Risks / Trade-offs

- Moving functions changes mock targets; every test that patched the old module is updated in
  the same change.
