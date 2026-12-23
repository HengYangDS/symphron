## Context

Measured on 2026-12-24 on one host: 2,384 session records with 12,433 messages and 675 answers to buttons.
Two of 33,644 records hold a history written again. An earlier attempt to take repeats once (0.9.0) was
withdrawn after three rounds of review: each version left a case in which a refused approval was granted.

## Goals / Non-Goals

**Goals:** no message is taken for the answer to a question it did not answer, whatever part of a history is
repeated and wherever a read stops.

**Non-Goals:** reading on when one read meets the same message twice. It still stops with an error, as
before: nothing is lost without a sign.

## Decisions

- **An offer is known by the id of its call.** The state keeps the id of each offer that is no longer open
  and the id of the message that closed it, or that none may. A repeated offer is set beside the open one
  and is answered by that message alone, so a whole repeat gives the same answers again.
- **Time tells what is older than the open offer.** Such a record was written again or was sent before the
  offer was made. It neither answers nor closes the offer. Without this rule a repeated history would close
  an offer that still waits.
- **The same rule corrects three real judgements.** Compared with 0.10.0 on all 675 real answers, two clicks
  that a notice sent earlier had cut off are answers again, and one message typed eleven seconds before
  the question is no answer.
- **Random histories are part of the tests.** 1,500 of them, repeated at random places and read in random
  parts, bind no message to another question.

## Risks / Trade-offs

- A message that was stored under the earlier judgement is not changed. Should its record be read again
  from the start, the new judgement differs from the stored one, and the update stops and says so. On this
  host that concerns three messages.
- The ids of all offers of a session stay in its cursor, about 60 bytes for each.
- Records without a time are judged by their order alone, as before.
