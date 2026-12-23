## Context

The projection kept the person's words and an agent's reading apart under two headings, "Basis" and
"To confirm". Nearly every item stands under both, so the separation doubled the lines.

## Goals / Non-Goals

**Goals:** every line tells an agent something it can act on; what is the person's and what is an
agent's stay distinct in every line; nothing is said twice.

**Non-Goals:** rewriting stored readings, and delivery in several parts.

## Decisions

- **The separation moves into the line.** `「」` holds the person's words, `→` begins the reading, and
  words that were not found among the stored messages are marked `unverified`. The header states once
  what may be acted on. What the record knows of an item (its state, that its reading is confirmed or
  waits for an answer) stands before the arrow, because a reading is free text. The place alone was not
  enough: of a reading that began with "(confirmed)" and quoted words in `「」` a small model believed
  both in three answers of five. So a claimed state is shown as a cut and the quotation marks are other
  ones; then five of five were right. Only the record's own spelling of a state is caught: the place
  and the header are what protects against others. The usual state, a reading not restated, is what the
  header describes.
- **Words tell by their length.** Below `telling_words` characters an item keeps its reading as one
  without words does. A list of phrases would have to be kept for every language. Twelve was chosen on
  the record that was measured: every item still fits, and a higher value left items out.
- **One item can be read alone.** The header names `item show` and not the body, which can be hundreds
  of kilobytes long. It names it every time: a reading is cut to its first sentence even when all items
  fit, and a small model that was not told the command made one up in two of five answers.
- **The time and place of words leave the delivery, not the record.** Time decides only when two items
  conflict, and a date on each of 126 items would cost about 900 characters. But the order of the items
  does not tell which words came later: in one real record 49 of 108 dated items stand after one said on
  a later day, and a small model took the lower line for the later words in five answers of five. With
  one sentence in the header, that the lines are not in order of time, it looked both items up in six of
  six.
- **The goal an item serves stays on its line.** The place of an instruction under its goal is part of
  what a person asks not to lose, and where goals are shown it costs a few characters.
- **A directory above the session's names no place.** A message that mentioned the folder of all projects
  selected the items of every one: 197 instead of 9, and 9,800 characters of other projects' items in a
  session that had no use for them. The cost: who works in a folder of a project and means the whole
  project by naming its top does not receive the items of its other folders, and a later prompt does not
  say so; the header of the projection counts them.
- **The hash goes.** It let an agent notice that the record had changed; a change is now told.
- **Waiting messages are told once and again after a new projection.** Repeating them at every prompt
  cost more than the reminder was worth. A projection that had no room for them leaves them to the next
  prompt; Hermes, whose every turn brings a projection, then counts none of them, as before.
- **The end of a turn is read from the session's record.** A prompt also arrives while a turn runs, and
  then nothing is late. The client writes a summary of its stop hooks when a turn ends; the name of
  that entry is data in the criteria. A client without it is judged by time alone, as before, so the
  line claims no more than that no update ran since, and that what was said may not be stored.

## Risks / Trade-offs

- An agent that looked for the headings "Basis" and "To confirm" no longer finds them.
- A short instruction that does tell, such as "delete it", spends room on a reading.
- When no stop hook runs at all, no summary is written and the lapse is not told; `install --check`
  reports a missing entry. The same holds should the client rename the entry, or write more than the
  read tail of 256 KiB between the end of a turn and the next prompt.
- After a compaction in the middle of a turn, a turn that stored nothing is told one prompt later.
- Every session that holds 0.8.0's marks is told its items once more: the mark of an item now leaves out
  the notes and takes in the item's state.
