# Design

## Context

The repository's lifecycle is ETHOS's: a Change is archived on its Work Lane, its head gets one full
proof, and `ethos land` and `ethos land --closeout` move it to `dev` and `main`. A full proof binds
to one head, so any commit after it, a ticked task or an archive, needs another. ETHOS also ships a
readiness run, `ethos prove --readiness --execute`, that runs every gate except `behavior` without
issuing an Attestation.

## Goals / Non-Goals

**Goals:**

- One full proof per landing, on the head that lands.
- No proof ticket queued while a fast gate fails.
- The installed command matches `dev` after each landing that changes `src/`.

**Non-Goals:**

- Changing ETHOS, its gates or the host admission rules.
- Installing anything automatically: the reinstall stays a step the agent runs.

## Decisions

- **Put the order in `rules.tasks` of `openspec/config.yaml`.** That is where OpenSpec hands rules to
  whoever writes a Change's tasks, and the rule that a Change never records its own landing is
  already there; the full proof joins it, and the order follows in the same sentence.
- **Use ETHOS's own readiness run as the fast check.** Measured on 2026-12-16 on `eb298ab`, at nice
  10, it took 7.97 s of wall time for 9.22 s user and 5.64 s system CPU time, a ratio of 1.86, and it
  ran every gate but `behavior`. No new script is needed.
- **Name the reinstall in `AGENTS.md` "Commands".** The installed command is the person's own hook;
  `AGENTS.md` is what every agent reads before it changes the repository.
- **Drop the two repeated rules** in `rules.specs` and `rules.tasks`: each restates the bullet before
  it with fewer conditions, and two versions of one rule leave the reader to choose.

## Risks / Trade-offs

- A Change archived before its proof is archived even when the proof then fails → the fix is a new
  commit on the same lane, followed by one proof of that head; nothing was landed in between.
- The readiness run does not run the tests → it only stops a ticket that would fail in seconds; the
  tests still run in the full proof.
