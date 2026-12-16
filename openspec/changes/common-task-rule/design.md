# Design

## Context

ETHOS's repository paradigm declares common OpenSpec rules for each artifact and requires each
`rules.<artifact>` list in `openspec/config.yaml` to begin with them unchanged; a repository adds
its own rules after them. `ethos status` and the full proof both report a changed common rule as a
required gap, and `ethos lane repair-paradigm` restores it. `ethos prove --readiness --execute`
runs the gates but not this check.

## Goals / Non-Goals

**Goals:**

- `ethos status` and the full proof report no paradigm gap.
- The repository's rule on the full proof and the order of the lifecycle steps stays.
- The fast check before a ticket catches every gap the full proof refuses before its gates.

**Non-Goals:**

- Changing ETHOS's common rules or its readiness run.

## Decisions

- **Restore the common rule and add the repository's rule after it.** This is the form the paradigm
  defines for a repository's own rules, and the result `ethos lane repair-paradigm` would give minus
  its duplicate: the repair keeps the rewritten bullet beside the restored one, which would state
  the same rule twice.
- **Add the full proof's preview to the fast check.** `ethos prove --full --expect-head <head>`
  without `--execute` reports the gaps the proof refuses and runs no gate; on the refused head it
  took 8.4 s. Together with the readiness run, it covers what the full proof checks before its
  `behavior` gate.

## Risks / Trade-offs

- A later change to ETHOS's common rules makes the restored text stale → `ethos status` reports it,
  and `ethos lane repair-paradigm` restores the new text.
