## 1. Items ledger and generated body

- [x] 1.1 Implement `src/symphron/record/items.py`: the ledger path, entry validation, latest
      version per id in creation order, render of the body text from versions and latest readings,
      and the comparison of a body file with the rendered text naming the first differing lines;
      done when unit tests cover an entry's shape, latest-wins, a version written twice, a
      malformed entry, rendering in field order, reading placement, an empty ledger, and a changed
      and a missing body.
- [x] 1.2 Implement the item commands (`add`, `change`, `read`, `state`, `withdraw`, `split`) and
      their validation in `items.py`: existing in-force record, identifier pattern, level and
      state lists, fields, required-field check with `body_defects`, reading version append, one
      atomic append per command, generated body rewrite and declared-hash update; done when tests
      cover every command, every refusal with the ledger and body unchanged, and the hand-edit
      stop.
- [x] 1.3 Add `symphron item` to `cli.py` with usage; done when CLI tests cover each subcommand's
      success and a refusal exit code and message.

## 2. Import and record init

- [x] 2.1 Implement the shared import path (`adopt`) and `symphron record import --record NAME`:
      parse the body, keep a read-only `body.before-items.md`, append version 1 entries and
      reading versions, write the generated body and adopted hash; done when tests cover import,
      refusal over an existing ledger or saved original, a refused grammar, and the missing-ledger
      state.
- [x] 2.2 Change `record init` to import an existing body or, with `--new`, create an empty ledger
      and generated body; done when declare tests cover both paths, the missing-path refusal
      without `--new` and the existing-path refusal with `--new`.

## 3. Projection, status and destinations

- [x] 3.1 Make `project` in `record/view.py` read items from the items ledger and the latest
      readings and stop reading or writing the body and the readings ledger; done when view tests
      cover projection from the ledger, the header digest, a missing body, and no reading written.
- [x] 3.2 Make `record status` count items, list defects and report a missing ledger or a hand
      edit from the ledger; done when status tests cover each state.
- [x] 3.3 Check destination item ids against the items ledger; done when the destination command
      tests cover an id from the ledger and a missing ledger.

## 4. Documentation

- [x] 4.1 Update the record section of `docs/en/guide.md` and `docs/zh/guide.md` to describe the
      items ledger, the item commands, the generated body, the hand-edit refusal and the import;
      done when guide tests pass.

## 5. Verification

- [x] 5.1 Run the full test suite, `openspec validate --all --strict`, and the format and lint
      checks on the changed files; done when all pass on the committed head.
