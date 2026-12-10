## 1. The record is created and reported

- [x] 1.1 Add `symphron record init` and `symphron record status`: the declaration names an absolute
      body and a scope, the ledgers folder is created, the body is not copied or changed, and the
      status reports the body's two hashes, item counts, last update, last delivery and expiry; done
      when a body kept outside the configuration folder is adopted with its bytes and modification
      time unchanged, and a body edited afterwards shows both hashes.
- [x] 1.2 Refuse a scope that overlaps another record's scope, naming both; done when the nearest
      enclosing and enclosed scopes are each refused and nothing is written.

## 2. The hooks serve by place

- [x] 2.1 Read `scope` from the configuration and serve a session whose working directory lies
      inside it, across Claude Code, Hermes and Codex; a record with session ids and no scope keeps
      serving exactly those sessions; done when a session inside a scope is served, one outside
      every scope is not, and a legacy session-id-only record behaves as before.
- [x] 2.2 On a session start outside every scope, return one line naming the directory and the check
      command for an enabled agent, and write no delivery; done when a start elsewhere produces that
      line and a start inside a scope does not.

## 3. The installation reports what is in force

- [x] 3.1 Report records in `install --check` through the same state `record status` uses, and
      report a machine holding hook entries and no record as a fault naming `record init`; done when
      the machine that produced this Change is reported as having no record in force.
- [x] 3.2 Name, per lifecycle event, the entries that are not Symphron's, changing nothing; done when
      a second projector's entry appears in the check's output and the file's bytes are unchanged.
- [x] 3.3 Compare each reply-form block with its source, and a named output style with the same
      source, reporting difference, absence and what cannot be verified; done when an edited source
      is reported with both hashes and an unnamed output style is reported as not verified.

## 4. The words and the checks

- [x] 4.1 Replace the guide's hand-written configuration with `record init` and state that session
      ids narrow a record rather than scope it, in English and Chinese; done when both guides name
      the command and neither requires `sessions`.
- [x] 4.2 State the practice in both guides: what a good item holds, when an agent must restate a
      reading, and that it reads an item before an action the item allows; done when each guide
      states the three and neither points to another skill for them.
- [x] 4.3 Record the change under `Unreleased` in `CHANGELOG.md`; done when that section names the
      record's creation, its scope, the check's reports and the guide's practice.
- [x] 4.4 The suite, static analysis, `openspec validate --all --strict` and the lane's format check
      pass on the commit; done when each reports pass.
