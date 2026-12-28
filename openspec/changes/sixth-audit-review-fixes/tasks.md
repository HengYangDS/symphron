## 1. CLI and screen

- [x] 1.1 Move the `--json` switch finder to `screen.asks_json` and use it in every command;
      make `destination_cli.command` compute it from argv.

## 2. Record core and record view

- [x] 2.1 Report a failed destination mark after a recorded destination with its true impact;
      make the no-hardlink mark fallback exclusive; prune `shown` against the record's ids.

## 3. Install

- [x] 3.1 Fix the Hermes item key column, uninstall home confinement and backup names, the
      refused skill in the manifest, and CRLF detection outside the block; restore the optional
      `mode` in `reading` and `atomic_bytes` in `install/fileio.py`.

## 4. Extraction and logging

- [x] 4.1 Catch `UnknownFormat` in `install/check.py`; decorate `hermes_chats`; restore the
      logging subsystem with its exports, call and tests.

## 5. Verification

- [ ] 5.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 5.2 Run the readiness proof on the committed head; done when it reports pass.
