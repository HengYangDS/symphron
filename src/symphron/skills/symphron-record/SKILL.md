---
name: symphron-record
description: Record an instruction the person gives, or a change to one, in the Symphron record, and write your marked reading of an item. Use when the person sets a new instruction, changes or narrows a boundary or scope, withdraws or replaces an earlier instruction, repeats an instruction, corrects your reading, or when you are about to act on an item that has no reading or whose reading does not fit what the person said.
---

# Symphron record

The record keeps the person's own words, your marked reading of them, and the state of agreement between the two. The hooks capture the person's words verbatim on their own. This skill adds the reading and keeps the record right; it is not the only way in. Without it the words are still stored, and the item simply has no reading yet.

## Steps

1. **Find the record and the item.** The projection above each prompt names the record and lists the items in force. Read the whole item, not only its projection line: `symphron item show --record NAME --id ID`. `symphron record status --json` lists the records and whether each is in force; `symphron item list --record NAME --json` lists every item with its level, state and where it applies.
2. **Quote the words verbatim.** `Words` is the person's own text, copied exactly from the stored message, each quoted passage wrapped in `「」` — the CLI reads the words only inside those marks. Never paraphrase or repair it, and leave the time out of `Words`: `symphron item show` prints the time beside the matched message. Words the CLI cannot find among the stored messages are shown as unverified, so copy from the stored message itself.
3. **Check for duplicates and conflicts.** Look through the listed items for one that already holds this instruction or its opposite. Change or extend an existing item rather than add a second one that says the same thing. When the new words contradict an older item, the later words win: move the older item to `replaced` (or `withdrawn`) and say which item replaces it. When the person repeats an instruction, the earlier handling failed; restate your reading again.
4. **Write the reading.** One item holds one instruction, written as a rule you can act on, with what it does not settle and which parts are inference. Choose the level: `goal`, `task`, `question`, `constraint` or `decision`. State the fields the level requires — goal and task: `Carrier`, `Plan`; constraint: `Held by`; question: `Answered by` — and write `none` with the reason when there is none. Add `--applies PATTERN` (or `--everywhere`) when the item applies only to some folders.
5. **Write it through the command**, as the agent and this session: `symphron item add --record NAME --id ID --level LEVEL --reading TEXT --field LABEL=VALUE ... --agent AGENT --session SESSION`. `ID` is a new identifier of capitals, a hyphen and a number, such as `G-1` or `C-2`; `AGENT` is your client's name (`claude-code`, `codex` or `hermes`); `SESSION` is the id the projection's first line gives after `Session`. Other commands: `symphron item change --record NAME --id ID [--level LEVEL] [--field LABEL=VALUE] ...` to change or extend an existing item, `symphron item read --record NAME --id ID --text TEXT` for a new reading, `symphron item state --record NAME --id ID --state STATE`, `symphron item withdraw --record NAME --id ID`, `symphron item split --record NAME --id ID --into ID --into ID`. With both `--agent` and `--session` the writer is the agent; with neither it is the person; with only one the command refuses.
6. **Give each of your messages its destination.** `symphron destination set --record NAME --agent AGENT --session SESSION --message ID --item ITEM`, or `--none acknowledgement|question|answer` when it points to no item. The projection's `No destination yet` section lists the messages that still need one.
7. **Restate your reading to the person.** One item per message: start with one of the phrases `symphron convention` prints (我这样理解 / I read this as), then a colon and the reading exactly as written in the record body. Restate at most three items in one reply, two sentences each. To ask the person to confirm a reading through the question control, name its item and version in the question: `[<ID> v<N>]`. Confirming a reading never approves an action; an approval question names `[A:<ID> v<N>]`.

## Do not

- Do not edit the record body or the ledgers by hand: change items only with `symphron item`.
- Do not invent words, times or agreement. Only the person's own answer confirms a reading; silence is not confirmation.
- Do not merge two instructions into one item to save an identifier; split them instead.
