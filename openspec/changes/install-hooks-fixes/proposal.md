## Why

The 2026-12-17 review found defects in how `symphron install` edits agent configuration and reports
it. The Hermes YAML editor misreads valid files around comments, quoted event keys, other
indentation and items whose `command:` is not first, and leaves item lines behind. Uninstall keeps
empty hook groups, treats a created file that is already gone as drift, and rewrites a file that
already matches its record. An installed entry whose timeout or type differs is never refreshed. The
plan and check misreport carrier blocks and unreadable sources, the check can treat an unread reason
as a trust status, and a hook entry's name can fall through to an argument. The command line drops
the hashes the specification requires and prints an unreleased run as a dictionary.

## What Changes

- The Hermes hook editor treats a `hooks:` block and an event's list as YAML allows: column-0
  comments inside the block, any indent greater than the event key's, quoted event keys, and an
  item whose fields are in any order. Removal drops the whole item, not only its first two lines.
- The install refreshes an existing entry whose type or timeout differs from the declared one, for
  JSON agents and Hermes, and uninstall drops a hook group that held only Symphron's entry.
- Uninstall reports a created file that is already gone as restored, returns early when a file
  already matches its recorded before-hash, and keeps a symbolic link while removing the file it
  created through it.
- A run directory name is unique within a second and a process and is created exclusively.
- The plan reports an existing carrier without a block as `would write`; the check reads a carrier
  once, distinguishes a missing source from an unreadable one, and reports a broken or unreadable
  block as not verified; block and source hashes are taken over the same stripped text.
- The check reads Codex trust text before any `unread:` reason and turns an unrepresentable source
  path into an unread state; a hook entry's program name stops at the first command word it cannot
  name and skips quoted `NAME=value` assignments.
- The reply-form block is separated from the rest of the file by one blank line, and removal leaves
  no residue.
- Dead code is removed: the unused carrier branches, the unused re-export and the unused `hooks`
  binding.
- `install --check` prints each unreleased run by name and says when its manifest is missing; the
  text output names both hashes for an uninstall mismatch and for a differing reply-form block.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix makes the code match the behaviour `openspec/specs/install/spec.md` already states.

## Impact

- `src/symphron/install/install.py`, `hermes_hooks.py`, `install_run.py`, `check.py`, `trust.py`,
  `entry_name.py`, `src/symphron/cli.py` and `src/symphron/delivery/__init__.py`, with tests in
  `tests/`. No specification, package metadata or other command changes.
