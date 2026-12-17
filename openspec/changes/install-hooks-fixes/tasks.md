## 1. Fix Hermes hook editing

- [x] 1.1 The Hermes editor reads a column-0 comment inside `hooks:`, a quoted event key, an item
      whose `command:` is not first, and a list indented deeper than the event key; done when each
      file is reported present or edited without a duplicate key.
- [x] 1.2 The Hermes editor refuses a three-space list and trailing whitespace on a non-item line,
      and removal drops the whole item including other fields and comments it owns; done when each
      test gets the refusal or the complete removal with the next item unchanged.

## 2. Fix entry refresh and uninstall

- [x] 2.1 An installed entry whose type or timeout differs from the declared one is reported stale
      and refreshed on apply for Claude Code, Codex and Hermes; done when a test with another
      timeout and a test without the type get the declared entry after apply.
- [x] 2.2 Uninstall drops a hook group that held only Symphron's entry; done when a drifted
      `SessionStart` file has no empty group and its before-hash is restored.
- [x] 2.3 Uninstall reports a created-and-gone file as restored and releases its run, and returns
      early as restored when a drifted file already matches its before-hash; done when both tests
      get `restored`, the run directory is gone and the file's formatting is untouched.
- [x] 2.4 Two runs in one process and second get separate directories, and a dangling symbolic link
      is kept while the file written through it is removed on rollback and uninstall; done when the
      tests get two manifests and a surviving link with no target.

## 3. Fix plan, check, trust and entry naming

- [x] 3.1 The plan reports an existing carrier without a block as `would write`; done when a test
      gets that state while apply writes the block.
- [x] 3.2 The check reads a carrier once, reports a missing `--reply-form` file and an unreadable
      one with different fixes, reports a broken or unreadable block as not verified, and hashes a
      matching output style with equal digests; done when each test gets that result.
- [x] 3.3 An unread reason that contains `/` does not trigger a trust fix hint, and a source path
      `realpath` rejects produces an unread trust state; done when both tests pass.
- [x] 3.4 A hook entry whose first command word cannot be named yields the variable name or `a
      command`, never an argument, and a quoted `NAME=value` is skipped; done when the traced
      examples pass.
- [x] 3.5 A reply-form block is written after one blank line and removal leaves no extra newlines;
      done when adding and removing a block on a non-empty file leaves the file as it was.
- [x] 3.6 Dead carrier branches, the unused `ConfigFault` re-export, the unused `hooks` binding and
      the unused `kept` list are gone and the apply catch-all chains its cause; done when the tests
      and static check pass.

## 4. Fix CLI install output

- [x] 4.1 `install --check` prints an unreleased run by name and its missing manifest; done when the
      text has no dictionary repr and names the run and the missing manifest.
- [x] 4.2 The text output prints both hashes for an uninstall mismatch and for a differing reply
      form block; done when each line carries the recorded and current hashes.

## 5. Verify the change

- [x] 5.1 The full test suite, static check and format check pass; done when each reports success.
