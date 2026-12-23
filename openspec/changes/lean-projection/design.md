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
  what may be acted on. A reading that is confirmed, or waits for an answer, says so in brackets; the
  usual state, a reading not restated, is what the header describes.
- **Words tell by their length.** Below `telling_words` characters an item keeps its reading as one
  without words does. A list of phrases would have to be kept for every language. Twelve was chosen on
  the record that was measured: every item still fits, and a higher value left items out.
- **One item can be read alone.** The header names `item show` and not the body, which can be hundreds
  of kilobytes long.
- **The time and place of words leave the delivery, not the record.** They matter when an item is
  examined, and the body has them.
- **The hash goes.** It let an agent notice that the record had changed; a change is now told.
- **Waiting messages are told once and again after a new projection.** Repeating them at every prompt
  cost more than the reminder was worth.
- **The end of a turn is read from the session's record.** A prompt also arrives while a turn runs, and
  then nothing is late. The client writes a summary of its stop hooks when a turn ends; the name of
  that entry is data in the criteria. A client without it is judged by time alone, as before.

## Risks / Trade-offs

- An agent that looked for the headings "Basis" and "To confirm" no longer finds them.
- A short instruction that does tell, such as "delete it", spends room on a reading.
- When no stop hook runs at all, no summary is written and the lapse is not told; `install --check`
  reports a missing entry.
