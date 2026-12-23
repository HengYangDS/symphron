## Context

Measured on 2026-12-24 on one host: 33,640 session files with 84,595 messages, 2,020 of them answers given
through a control. In 25 files a record stands twice with one id and one time, always with the same content;
two of them hold a history written again. In 47 cases one id stands at two times, and those are two messages.

Earlier attempts each left a case in which a refused approval was granted: 0.9.0's was withdrawn after three
rounds of review, and the first version of this Change told a repeat by its time, so a notice sent earlier
left a question open for a "Yes" meant for something else.

## Goals / Non-Goals

**Goals:** a history that is written again, whatever part of it and wherever a read stops, gives what it gives
once. Where the record does not show that a message answers a question, it does not.

**Non-Goals:** the questions of a session that no cursor remembers, such as a record that was replaced: it is
read from its start, as before.

## Decisions

- **A record is known by its id and its time, and by what it held:** a question by the ids of its calls, a
  message by its content. The state keeps a mark of 16 characters for each one judged, and a known one is left
  out. Nothing has to be guessed from the order of times, and no list of open and closed offers is kept. A
  question written again with other fields is still known, so it cannot open again. A message with a known id
  and time and other content is not known, and stops the run where it is returned or stored, as before. The
  session is not part of the mark, for a cursor belongs to one record file.
- **One judgement serves both walkers.** What the words leave out as known, the question log is not given. A
  second judgement there took a refused question for one that was shown when only the question was repeated.
  Of any other record the log leaves a repeat out within one read, and the store does so across reads, as
  before. Such a read stopped, and with it every later update of that session; it now stops only where the
  record shows something else the second time.
- **Every new user-role record closes the open offer,** as before, also one sent earlier. Time decides only
  whether it answers the offer it closes: not when it was sent before, or when the times cannot be compared.
- **An earlier version's cursor is learned again.** It holds no marks, so the record is read from its start for
  the marks alone, up to where the cursor stood; then the reading goes on. What was judged there is stored and
  not returned again. A long record takes several updates, each going on where the last stopped, and the
  status counts the bytes left. The old place is kept with its line's hash, so a record that was cut or
  replaced meanwhile is read from its start as a new one. Going on without the marks would keep the fault for every session now open.

## Risks / Trade-offs

- Compared with 0.10.0 on all these files, two messages are no longer answers: they were typed 11 and 2.5
  seconds before the question was asked. One file that stopped is read whole. Nothing else differs.
- What was stored under the earlier judgement is not changed. A record that is replaced and read from its
  start stops when it holds such a message, and says so.
- The marks take 20 bytes each. The longest session has 10,050 of them, 200 KB in its cursor.
- A click that a notice cut off is the person's own words, not an answer. This was so before; two such clicks
  are known. The person is asked again.
