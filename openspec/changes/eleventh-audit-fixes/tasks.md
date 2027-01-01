## 1. Record core

- [x] 1.1 Fix the record core findings in `record/config.py`, `destinations.py`, `record.py`,
      `state.py`, `registry.py`, `destination_cli.py` and `redact.py`, with a failing test per
      behavior.

## 2. Record view

- [x] 2.1 Fix the record view findings in `record/view.py`, with a failing test per behavior.

## 3. CLI and delivery

- [x] 3.1 Fix the cli and delivery findings in `cli.py` and `delivery/`, with a failing test per
      behavior.

## 4. Extraction

- [x] 4.1 Fix the extraction findings in `extraction/extract_codex.py` and
      `extraction/hermes_chats.py`, with a failing test per behavior.

## 5. Install

- [x] 5.1 Fix the install findings in `install/hermes_hooks.py`, `install/entry_name.py` and
      `install/check.py`, with a failing test per behavior.

## 6. Verification

- [x] 6.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 6.2 Run the readiness proof on the committed head; done when it reports pass.
