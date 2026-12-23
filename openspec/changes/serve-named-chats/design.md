## Context

Hermes's store holds for each session its `source`, `chat_type`, `chat_id` and `cwd`. A chat on a messaging
channel has no `cwd`, and keeps its `chat_id` when a new session begins. The bot behind it answers whoever
writes to it, each in a chat of their own.

## Goals / Non-Goals

**Goals:** the person's own private chats are served and stored; nobody else's is.

**Non-Goals:** group chats, in which others read the answers; chats of other clients; an option of
`record init`, while the line is written once by hand.

## Decisions

- **By chat, not by channel.** To name a channel would take the next person who writes to the bot for the
  owner, store that person's words as pending words of the record and show them the owner's instructions.
- **Only a private chat without a directory.** A group is not served even when its id is named. Where the
  store states a directory, the directory decides as before.
- **No directory selects no project.** With neither a directory nor a message text the projection shows every
  item, as a preview does. A chat is therefore projected as at the filesystem root, which lies in no
  project: the items that apply everywhere remain.
- **The check lists the chats, the chat does not.** The line a conversation without a directory begins with
  names neither the chat nor the setting, because whoever writes there could ask the agent to add it.

## Risks / Trade-offs

- What is shown in a chat can be repeated in the answer, on a channel of another provider. The person
  decides that by naming the chat.
- The check reads the store of the home it checks, not one that `HERMES_HOME` names.
