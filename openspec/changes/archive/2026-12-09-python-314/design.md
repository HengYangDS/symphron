## Context

Read on this host on 2026-12-09: the repository declared `requires-python = ">=3.12"` and pinned
Python 3.12.16 in its mise toolchain. ETHOS, di-effect and openai-responses-proxy each declare
`>=3.14,<3.15` and pin 3.14.10. CPython's newest 3.14 patch is 3.14.11, tagged on 2026-12-08 at
12:24 UTC, less than 24 hours before this Change began; the newest 3.14 build that mise lists is
3.14.10, tagged on 2026-10-25.

## Goals / Non-Goals

**Goals**

- One declared interpreter range, the same as the sibling repositories, and a pinned interpreter
  inside it that the suite, the proof and the lock all use.

**Non-Goals**

- Using language features that only 3.14 has. The Change moves the floor; it does not rewrite code.
- The Codex adapter's `adapters/codex/hooks/deliver.py`. Its `hooks.json` runs it as the bare
  `python3`, which on macOS is the system interpreter (3.9), so it stays outside the package's range
  and keeps the syntax that interpreter reads.

## Decisions

1. **The range is `>=3.14,<3.15`.** It matches the sibling repositories, and the owner ruled out
   3.15. The upper bound stops a resolver from choosing an interpreter the suite has never run on.
2. **The pin is 3.14.10.** It is the newest 3.14 release that is at least 24 hours old and has a
   build that mise can install; 3.14.11 is neither yet. A later patch moves the pin in its own
   change, after the same wait.
3. **The lock files are regenerated, not edited.** `uv lock` and `mise lock` write them with the
   pinned tools, and `uv lock --check` must then pass.
4. **Lint targets follow the declared range.** No lint configuration in this repository names a
   target version; ruff reads `requires-python`, so its target becomes 3.14. Run on 2026-12-09 with
   ruff 0.17.6 and target `py314`, its upgrade rules (`UP`) report nothing in `src`, `tests` or
   `adapters`, so no code changes.

## Risks / Trade-offs

- **A person on 3.12 or 3.13 can no longer install the package.** That is the point of the floor;
  the sibling repositories already require 3.14.
- **The system `python3` still runs one adapter script.** If that script ever imports the package,
  it will need the pinned interpreter; today it does not.
