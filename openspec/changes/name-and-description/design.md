## Context

On 2026-12-09 the project moved on GitLab into the subgroup `dig/misc/tools/agent-collaboration`,
its display name became `Symphron`, and GitLab and GitHub were given one identical description. The
sibling projects in the same GitLab group each use their display name as their README heading and
the same plain description on both forges. Read the same day in this repository: `VERSION` and
`pyproject.toml` hold 0.2.0, `CHANGELOG.md` has dated sections for 0.1.0 and 0.2.0, and the tags
`v0.1.0` and `v0.2.0` exist on both peers. `.ethos/release.toml` names the peers by remote name
only, so the move changes no declaration.

## Goals / Non-Goals

**Goals**

- One description, kept in `pyproject.toml`, which the forges copy.
- A README whose heading is the display name and whose prose does not go stale at the next release.

**Non-Goals**

- Changing a forge's settings. They already carry the description; this Change only makes the
  repository hold the same words.
- Editing archived Change files, which record what was decided then.

## Decisions

1. **`pyproject.toml` holds the description.** It is the field a package index and any later
   packaging read, so it is the one source; the forges' project descriptions copy it word for word.
2. **The README points to the release record.** It names `CHANGELOG.md` instead of a version, so
   the release state has one owner (`VERSION` with the changelog's dated sections) and the README
   needs no edit at the next release.
3. **The opening paragraph states the product, not a metaphor.** It says what the product keeps,
   records and puts in front of each agent, in terms that agree with the description. The promise of
   a report for the person to decide on goes: no specification or module produces one.

## Risks / Trade-offs

- **A forge description edited by hand drifts again.** Nothing in this repository can refuse a
  forge's own field; the next person who changes the description changes `pyproject.toml` first and
  copies it, as the requirement states.
