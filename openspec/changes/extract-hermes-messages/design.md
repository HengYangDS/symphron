## Context

Read on Hermes 0.23.2: table `messages` (`role`, `content`, `api_content`, `display_kind`, `_compressed_summary`, `observed`, `active`, `compacted`, `message_uid`, `timestamp`) and table `sessions` (`source`, `model_config`).

## Goals / Non-Goals

**Goals:** read the store read-only; return one message per `message_uid`, its text from `content`; keep an archived message standing and say when a message was taken back; leave out generated rows and delegate child sessions, counted.

**Non-Goals:** reading `api_content` as the person's text; grouping copies across sessions; inferring the person from the session source; writing to the store or to a live session; carrying a display kind or source the criteria do not know.

## Decisions

- **The typed text is `content`, never `api_content`.** `api_content` is what was sent to the model: the same text with injected context appended. Recording it would put the client's words in the person's mouth.
- **No Hermes message is the person's own words on the store's evidence.** The store has no per-message statement of who typed. The session source (desktop, terminal, scheduled run) is a clue about the channel and is shown beside the message.
- **Rows that share a session and a `message_uid` are copies of one message.** When Hermes rewrites a transcript it keeps the replaced rows and inserts the message again under the same uid, so one message can have several rows. One message is returned per uid. On the store this was checked against, 200 rows are 178 messages.
- **Archived is not withdrawn; taken back is said only when no copy stands.** `active = 0` with `compacted = 1` means a compaction moved the row out of the live context: the person still said it. `active = 0` with `compacted = 0` marks a row that was replaced. A message with a copy that is live or archived stands, and its text is that copy's; a message all of whose copies were replaced was taken back, and its evidence says so, so that a later step can keep it out of what is in force.
- **A delegate child session is left out whole**, as a sub-agent thread is for Codex: its prompts were written by the parent agent. The marker is `_delegate_from` in the session's `model_config`.
- **Unknown values stop the run** for the session source and the display kind, because a new value may be a new way for a program to write a user row. A store without the columns above stops the run as well.
- **A reply to the client's question control is stored in the tool row, not as a user row.** The `clarify` tool returns one JSON object holding `responses`, and each response states its question, its status (`answered`, `skipped` or `unanswered`) and the answer itself. An answered response is returned as a control reply with its question, citing the tool row; skipped and unanswered ones are counted as left out; a status the criteria do not know stops the run. A multi-select answer, stored as a list, is returned with its items in order joined by `"; "`. One row can answer several questions, so the message's identity includes its question.
- **A mid-turn steer is the person's text inside the client's marker.** A user row with display kind `steer` holds the marker `[OUT-OF-BAND USER MESSAGE — …]`, then the text, then `[/OUT-OF-BAND USER MESSAGE]`; the text inside is returned as a pending message whose evidence says it was a mid-turn steer. A row of that kind in any other form stops the run, since the client's frame is what tells it apart from the agent's words. The store also keeps, under one uid, an archived copy of the same text whose row lost the display kind; the message is a steer when any of its copies says so, and the wrapper is removed from whichever copy stands.
- **A message copied into a branch session is returned once, in the session where it was first said.** The client's `/branch` copies the parent's rows into a new session marked `_branched_from` in `model_config`, keeping each row's `message_uid`. Rows that share a uid and sit in one branch lineage are one message, placed at the ancestor session; the copies in the branch are counted as left out. A uid shared by sessions that are not in one branch lineage stays two messages, as before, and nothing is guessed about it.
- **Rows of a role the criteria list as not the user's are not messages.** On the store read on 2026-12-06 it holds three: `assistant`, `tool` and, in the two channel sessions, `session_meta`, a client marker whose content is always empty. They are neither returned nor counted as user records left out; a role outside the two lists stops the run.
- **The criteria follow the client that writes the store.** The sources and display kinds were re-read on Hermes 0.23.5 (store schema 33) on 2026-12-06: `weixin` and `wecom` carry user messages (19 and 8), `gui` sessions exist, and `steer` is the only display kind on user rows; `failed_turn` sits on assistant rows only.

## Risks / Trade-offs

- A program may write into an interactive session and look like the person → every message is pending, so the person confirms it before it counts.
- A summary row can carry the uid of the message it replaced in the live context → generated rows are set aside before copies are grouped, so the summary never stands in for the message.
