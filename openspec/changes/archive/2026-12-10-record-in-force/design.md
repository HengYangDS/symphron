## Context

Symphron's own sentence is that it keeps a person's instructions in force across their coding
agents. Read at the level of the problem, the record is the interface between a person and their
agents: the words are the root, a reading is a version, agreement is computed from evidence, and the
projection is derived. Everything else — hooks, carriers, the reply form — is carriage.

The product's specifications already model the record closely: a body read by its grammar, readings
kept by version, quotes verified against stored messages, agreement computed from three ledgers, a
projection that separates basis from what is to be confirmed, and a delivery hook per agent that
projects on each prompt and stores the turn's words at its end.

What today's state exposes is not a gap in that model but a gap between the model and being in use.
Read on 2026-12-10 on the machine this product was built on: `symphron hook claude-code` is installed
at SessionStart, UserPromptSubmit and Stop; `install --check` reports every agent present; and
`~/.config/symphron` holds only `install/`, no record. An older projector outside the product serves
the same three events from a Markdown body kept elsewhere, so the prompts in force are that one's.
The question log is supposed to record what the person was shown; with two projectors, it records
only what one of them showed.

From that reading, the invariants this Change holds the product to:
1. The person's words are the root; readings, state and projection are derived, and no second copy
   of the words exists.
2. Agreement is computed from evidence and never asserted by a file.
3. One record has one body, and one agent context receives one projection.
4. The product knows at every moment whether the record is in force; a hook that serves nothing is
   the product's failure, not the person's misconfiguration.
5. The text belongs to the person, the mechanics to the product.

## Goals / Non-Goals

**Goals**

- A record exists because a product command made it, and its state is reported by the product at
  any time, not discovered at prompt time.
- A record is in force in a place the person works, not in a list of session instances they keep by
  hand.
- The person can see, from one command, every record, every agent it reaches, and every other tool
  that writes to the same lifecycle events.

**Non-Goals**

- The record grammar, the agreement computation and the projection's own rules; those are settled.
- An agent's writing style, beyond the convention block the product already installs.
- Removing another tool from a machine; the check reports what it sees and changes nothing.
- Migrating any particular machine, including the one this was built on; that follows the Change as
  a host act.

## Decisions
1. **The product creates the record.** `record init` adopts an existing Markdown body or starts one,
   writes the declaration, creates the ledgers folder, and prints the record it made. The body is
   never moved or copied: it stays where the person keeps it, under their version control, while the
   ledgers stay under the configuration folder. The alternative — keeping the hand-written
   `config.toml` and documenting it better — leaves the state that produced this Change: hooks
   present, record absent, and nothing to say so.
2. **One status serves the record and the installation.** `record status` and `install --check` read
   the same computation: per record, the body and its hash, items by state, the last delivery, the
   last update's outcome, the expiry, and the agents reached. A check on a machine with hooks and no
   record reports that as a fault and names the command that fixes it. Two commands computing the
   same state would eventually disagree, and the person would have to know which one to trust.
3. **Scope is a place.** A record declares one or more absolute directories; a session is served
   when its working directory lies inside one. `sessions`, when present, narrows the served set to
   those ids, which keeps a record used for one experiment expressible. The alternative — keeping
   session ids required — makes the person the product's registrar: ids are short-lived, the list is
   stale in both directions, and a stale entry is silent. Codex's hook already decides by an enabled
   directory while the other two decide by id; this Change gives the three one model.
4. **Two records never overlap.** `record init` refuses a scope that holds, or is held by, another
   record's scope, naming both. Choosing between two records at projection time would make the
   projection depend on a precedence rule the person cannot see; refusing at creation keeps the
   question where the person can answer it.
5. **The check names the other writers.** The product cannot read another tool's intent, but the
   files it already parses list the entries at each event. The check names, per event, the entries
   that are not Symphron's, so a second projector is visible in one line. It does not interpret,
   disable or remove them.
6. **The reply form is compared, not assumed.** A block the product wrote is compared with the file
   it was copied from, byte for byte; where the person names an output style, that file is compared
   the same way. Where neither can be read, the check says it could not verify and names what to
   compare by hand. Claude Code's carrier is the person's output style, which the product does not
   write; saying "present" about what it never wrote would be a claim it cannot support.
7. **Expiry is a state, not a silence.** A record past its end date is reported as expired with the
   one command that extends it, in both status and check.
8. **One owner reads the configuration.** `record/config.py` parses `config.toml` and answers the two
   questions the rest asks of it: which record serves this session, and whether a directory lies in
   any record's scope. The delivery hooks, `record status` and `install --check` all call it. The
   alternative, which this Change began with, is a parser per entry point: two parsers drifted in
   days, refusing a relative scope in one and accepting it in another, and comparing paths without
   resolving symbolic links, so `/tmp` and `/private/tmp` were different places. A rule about a
   record is written once, and no entry point can answer it differently.
9. **The line reaches an agent through the channel that agent reads.** Claude Code and Codex state a
   session start, and the line goes in their own output; Hermes has no session-start shell event, so
   its first `pre_llm_call` is the session's start, and `extra.is_first_turn` is how the client says
   so. A record past its end date still holds its scope: its directories are covered, so they never
   get the line, though the record serves nothing there.

   Both clients state the session's start source as one of `startup`, `resume`, `clear`, `compact`
   or `fork`, and match the installed matcher against it (Claude Code's hooks reference, Codex's
   hooks reference, read 2026-12-11). The product installs `startup|resume|compact|fork`: the
   projection is sent on the sources whose conversation already holds earlier projections
   (`resume`, `compact`, `fork`), while `startup` receives none and its first prompt receives one;
   every one of these sources receives the "no record covers" line, which is the case the matcher
   exists for. `clear` is left out, as a cleared context holds no earlier projection. An entry the
   product finds under an older matcher is reported `stale` and replaced by the apply, never added
   beside: two entries would both match `resume` and deliver twice.

## Risks / Trade-offs

- **A record is in force only where its scope reaches.** A session started outside every scope
  receives no projection, where a session-id list would have served it. Mitigation: the check lists
  every scope, and a session start outside all scopes gets one line saying no record covers the
  directory — only for agents the person enables.
- **Adopting a body gives the product write access to a file the person owns.** Mitigation: init
  writes the declaration and the ledgers only, prints the body's path and hash, and never edits the
  body; the status repeats the hash so a change outside the product is visible.
- **Two records refused for overlapping scopes may be a real need** — one record for a subtree. The
  refusal names the parent, and the person narrows the parent's scope or accepts the parent record;
  a later Change can add a precedence if a real case appears.
- **`sessions` remains, so two models still exist for a while.** It is a narrowing, not a scope, and
  the guide says so; removing it is a later Change once no record needs it.

## Migration

- A `config.toml` whose records name `sessions` and no scope keeps serving exactly those sessions:
  a record with no scope serves the sessions it lists, so the old file behaves as it did.
- `record init` writes the new declaration for new records; the guide's hand-written example is
  replaced by the command, and states that `sessions` is optional narrowing.
- The machine this was built on is migrated by hand after the Change lands, and is not part of its
  acceptance: adopt the existing body, compare the two projections line by line, retire the older
  projector, then point the output style at the reply-form source and check it.
