## Context

Facts read on this host on 2026-12-08, for the shapes the command writes:

- Claude Code reads hooks from `~/.claude/settings.json` under `hooks`: an event maps to matcher
  groups, each holding `{type: "command", command, timeout}` entries. The installed file carries
  many foreign entries, so every write must preserve them byte for byte around the one entry added.
- Codex reads `~/.codex/hooks.json` with the same event/matcher/hooks shape (checked against
  0.174.0's documentation and binary on 2026-12-08), and requires a person to trust each changed
  hook by its hash.
- Hermes keeps `hooks:` as a YAML mapping of event to a list of `{command, timeout}` entries
  (`~/.hermes/config.yaml`, read 2026-12-08); the standard library has no YAML writer, and the
  product form forbids guessing structure, so this Change does not write it.
- The reply form is the person's text and the repository may not contain it; a block is written
  from a path the person names, between markers Symphron owns.

## Goals / Non-Goals

**Goals**

- One command that plans before it writes, backs up per run, rolls back a failed run, uninstalls
  only what it wrote, and shows the state without changing anything.
- The command is the only writer of what it owns: an entry whose command is exactly
  `symphron hook <agent>`, and the text between Symphron's markers.
- The person's own records, foreign hooks, their trust and their reply form stay untouched.

**Non-Goals**

- Writing Hermes's hook entries (YAML; deferred to its own Change with a native writer).
- Writing Claude Code's output style (the person's UI choice; the check reports it).
- Plugins, team or managed installations, and any service or daemon.

## Decisions

1. **Plan is the default.** `symphron install` with no flag prints the plan and writes nothing;
   `--apply` is the only writing operation, and it carries out exactly the plan shown.
2. **Ownership by exact command and markers.** An entry is Symphron's only when its command is
   exactly `symphron hook <agent>`; the block is Symphron's only between
   `<!-- symphron:reply-form:begin -->` and `<!-- symphron:reply-form:end -->`. Other tools' entries
   are preserved and ours is added beside them; a configuration that cannot be read as its format,
   or a block whose markers do not pair, stops that file's item with a line naming it, and nothing
   at that file is written.
3. **One run, one backup.** Each applying run writes `$SYMPHRON_HOME/install/<run>/manifest.json`
   holding every touched file's before bytes and hash before the first write; a failure restores
   every file of the run and removes the run directory.
4. **Atomic writes.** Each file is written to a sibling scratch file and renamed into place, so a
   reader sees the old file or the new one.
5. **Uninstall verifies hashes.** It removes the entries and blocks the manifests say the run
   wrote, then checks every file's SHA-256 against the recorded before-hash; a mismatch is
   reported, not forced.
6. **The reply form is external.** `--reply-form PATH` reads the text from the person's file; the
   repository ships no copy. Without the flag the block is neither written nor removed.
7. **Check is read-only.** It reports presence, the command on `PATH`, and any run whose manifest
   was not released, and changes nothing.

## Risks / Trade-offs

- **JSON round-tripping.** The writers load and re-serialize the configuration; key order and
  formatting of foreign content are not byte-preserved even though values are. The before-bytes
  backup is the guarantee: uninstall restores the file exactly, and a rollback restores it exactly.
- **Concurrent edits.** Apply re-reads each file and adds only what is missing, so an edit made
  between the plan and the apply is merged rather than overwritten; a file changed by someone else
  while the run writes is caught by the run's own record, and the run is restored (apply) or the
  file is named and left with its removal done (uninstall).
- **Codex trust.** A written entry becomes active only after the person trusts it in `/hooks`;
  until then it is a planned-but-inactive delivery and the check says so.
- **Hermes hooks are out of scope.** Hermes reaches the record only after its own Change lands the
  YAML writer; the check reports Hermes as unsupported rather than pretending.
