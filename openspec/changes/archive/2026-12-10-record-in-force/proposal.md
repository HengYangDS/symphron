## Why

The product installs delivery and stops there. On the machine it was built on, all three agent
hooks are present and `symphron install --check` reports every agent, yet no record exists:
`~/.config/symphron` holds only `install/`, and an older script outside the product does the
projecting. A record is declared by hand in `config.toml` and bound to a list of session ids the
person maintains; the check reports hook entries, not records, so "installed but serving nothing"
stays invisible until a prompt runs. The same lifecycle events also carry that older projector, and
the question log's premise — what the person was shown — is unsound whenever the product is not the
only thing projecting.

## What Changes

- `symphron record init --body PATH --scope DIR` creates or adopts a record: it writes the
  declaration, makes the ledgers folder and prints what it did. `symphron record status` reports
  each record's body and text hash, its items by state, its last delivery, its last update outcome,
  its expiry, and the agents whose carriers hold its projection.
- A record's scope is one or more directories, not a list of session ids. The three hooks decide
  whether a session is served by where its working directory lies; `sessions` narrows a record when
  given and is no longer required.
- `install --check` reports records through the same status, and lists the entries other tools hold
  at the same events, so that a second projector is visible.
- `--check` compares each reply-form block's text with the source file, and a named output style
  with the same source, reporting drift, absence, and what it cannot verify.
- The guide states the practice an agent follows with a record: what a good item holds, when it must
  restate a reading, and that it reads an item before an action the item allows, in English and
  Chinese.
- `CHANGELOG.md` records the change under `Unreleased`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: a record is created by the product, its state is reported, and its scope is a directory.
- `delivery`: the three hooks serve a session by the record's scope, narrowed by `sessions` when the
  record names them.
- `install`: the check reports records and the entries other tools hold, and compares the reply form
  with its source.

## Impact

- `src/symphron/record/`, `src/symphron/delivery/`, `src/symphron/install/` and `src/symphron/cli.py`.
- `docs/en/guide.md`, `docs/zh/guide.md` and `CHANGELOG.md`.
- A `config.toml` written before this Change keeps working: a record without a scope serves the
  sessions it lists, and `sessions` still narrows. The refusal that a record lacks `sessions` goes.
- Migrating the machine this was built on — retiring the older projecting script — is a host act
  outside this repository, and follows the Change rather than belonging to it.
