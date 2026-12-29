## Context

The criteria declare `mcp__ccd_turn__wrap_up` as buttons with `question = "ask"` and
`options = "actions"`. The tool accepts `actions` without `ask` and draws no box. The sixth audit
made a missing `ask` beside non-empty `actions` an `UnknownFormat`, and the parser also opened an
offer from such a call.

## Goals / Non-Goals

Goals: such a call reads as a call that showed nothing; a later typed message equal to one of its
labels stays the person's own words. Non-goals: changing what a call with an `ask` records.

## Decisions

- In `_control_questions`, a buttons control with no question returns no question; only a
  question present and not text is refused.
- In the buttons branch of the record walk, the offer is opened only when a question is present;
  a call without one withdraws any offer still open.

## Risks / Trade-offs

A record whose result says buttons were shown while the call has no `ask` is not detected; the
app never draws buttons without an `ask`.
