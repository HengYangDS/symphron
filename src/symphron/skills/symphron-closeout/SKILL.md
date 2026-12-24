---
name: symphron-closeout
description: Close out work against the Symphron record and report to the person — check each item against current evidence, decide what to report and in which form, and write the conclusion through the CLI. Use when a piece of work ends, when the person asks for a report or for where things stand, or before handing work to another session.
---

# Symphron closeout

A report carries what you know into the person's understanding so they can decide or act on it without asking back. This skill is for the end of a piece of work and for any report on where things stand.

## Steps

1. **Read the record.** The projection names the record and the items in force. Read the whole item for every one the work touched: `symphron item show --record NAME --id ID`. `symphron item list --record NAME --json` lists all items with their states.
2. **Check each item against current evidence.** For each item, look at the present state itself — the file, the command output, the commit, the proof — and judge: done (with the evidence), not done (who does it and when), deferred, replaced, or unproved. Do not report from memory or from an earlier report. Name what you did not verify as unproved, with what would prove it.
3. **Decide what to report.** The answer to what the person asked comes first. Then open items: at most one blocking decision, in one line, with the realistic options, your recommendation, what you do without an answer and when, and what waiting costs. Then what is not done and who does it, then what happened, then one closing line for anything material and unproved.
4. **Choose the form for the scene.** The reply form in your instructions says how. When nothing waits on the person, one to three sentences. When something waits on them or several results end, the full report. Give every claim its basis — fact (where and when it was read), assumption (what changes if it is wrong), inference (what it rests on and how strong) — and every number its unit and source. Leave out what the person does not need to decide or act.
5. **Write the conclusion through the command.** Mark each item whose state changed: `symphron item state --record NAME --id ID --state done|deferred|replaced --agent AGENT --session SESSION`, and `symphron item read` when the reading changed. Do not write run receipts by hand: the hooks and the command write those.
6. **Read your report before sending it.** Read it as someone who has seen nothing else: can they decide or act from this message alone? Name what is missing or unproved instead of guessing.

## Do not

- Do not report a check you did not run, a file you did not read, or a state you did not verify.
- Do not restate what the person already knows, or say a thing twice.
- Do not let the form hide a risk, an irreversible step or an error.
