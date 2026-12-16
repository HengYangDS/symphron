# Design

## Context

Before a full proof's ticket is queued, the head must pass every check that ends in seconds. The
readiness run covers the gates but not the repository paradigm; `ethos status` reports the paradigm
and the lane's other required gaps. The full proof's preview without `--execute` reports
`full_proof_requires_execute` on every head, ready or not.

## Goals / Non-Goals

**Goals:**

- A check before the ticket that can pass on a ready head and that reports a changed common rule.

**Non-Goals:**

- Changing ETHOS's readiness run or its preview.

## Decisions

- **Name `ethos status` beside the readiness run.** On the head that the full proof refused for a
  changed common rule, `ethos status` reported the same gap and the readiness run passed; after the
  fix, `ethos status` passed. It is the command `AGENTS.md` already tells every agent to run first.

## Risks / Trade-offs

- A refusal that neither command reports still reaches the queue → the full proof reports it, and it
  is added here then.
