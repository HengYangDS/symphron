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

## Risks / Trade-offs

- A program may write into an interactive session and look like the person → every message is pending, so the person confirms it before it counts.
- A summary row can carry the uid of the message it replaced in the live context → generated rows are set aside before copies are grouped, so the summary never stands in for the message.
