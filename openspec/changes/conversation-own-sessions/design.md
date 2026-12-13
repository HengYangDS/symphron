## Context

`record-ledger-reach` (2026-12-11) let a record list the conversation ids it serves, because one
desktop conversation takes several client session ids. The hook reads the id from the environment
variable the criteria name, `CLAUDE_CODE_HOST_SESSION_ID`. That design noted the variable is
inherited by the processes the client starts, so that hooks see it; it did not consider that one of
those processes can be another Claude Code client, which then runs the same hooks for its own
session.

What was read on this host on 2026-12-13 (client 2.1.345 under the desktop app, 2.1.346 from
Homebrew):

- A `claude --print` started from a Bash subprocess of a desktop session ran hooks whose environment
  held the parent conversation's `CLAUDE_CODE_HOST_SESSION_ID`, its own `CLAUDE_CODE_SESSION_ID`
  (equal to the payload's `session_id`) and its own `CLAUDE_PID`. The payload carried no field that
  says the session was started by another client.
- The session record of such a client marks its lines `entrypointInherited: true`; the records of
  desktop sessions never do. At the first `UserPromptSubmit` the record held no such line yet.
- The environment of the client process the desktop app starts, read with `ps -E`, holds neither
  `CLAUDECODE` nor `CLAUDE_CODE_CHILD_SESSION`. Claude Code's documentation states that
  `CLAUDE_CODE_CHILD_SESSION` is set only in subprocesses Claude Code itself starts.

## Goals / Non-Goals

**Goals:** a conversation id names only the sessions of the client the host started for that
conversation; records narrowed by `sessions` or `scope` behave as before.

**Non-Goals:** reading the desktop app's own conversation store; changing what the ledgers read;
the plugin that starts the child client.

## Decisions

### 1. The client process's own environment decides

A client started by a Claude Code process received `CLAUDE_CODE_CHILD_SESSION` in its own
environment, because it was started inside one of that process's subprocesses. A client the host
started did not. The hook's own environment cannot tell them apart: the client sets the same
variables for its hooks either way. So the hook reads the environment of the client process,
whose id the client gives its subprocesses in `CLAUDE_PID`, and drops the conversation id when that
environment holds `CLAUDE_CODE_CHILD_SESSION`. Both names are client facts and live in
`criteria/claude-code.toml`, beside the conversation variable.

Rejected:

- **The session record's `entrypointInherited`.** It is the client's own statement, but the record
  holds no line with it at the first prompt unless another hook wrote one first, and a judge-style
  client has only one prompt.
- **The desktop app's conversation file** (`claude-code-sessions/…/local_<id>.json`, with
  `cliSessionId` and `priorCliSessionIds`). It names exactly the conversation's sessions, but it is
  private to the app, lives under per-account and per-organisation folders, and differs between the
  app's builds on this host (one build's files carry no session fields).
- **`CLAUDE_CODE_SESSION_ATTENDED`.** It differed (0 in the child, 1 in the desktop session), but it
  is undocumented, and what it holds in a scheduled desktop run was not read.
- **The session record's folder.** The client keeps records by working directory, so a child
  started in the conversation's own folder writes its record beside the conversation's.

### 2. Read only when the conversation would decide

The hook reads the client process's environment only when a record in force lists the conversation
id the client states and does not list the session's own id, so that the conversation alone would
decide; every other hook call is unchanged.

### 3. Unreadable means unchanged

When `CLAUDE_PID` is absent or not a number, or the environment cannot be read (the process is
gone, the operating system refuses, `ps` is missing), the conversation id names the session as
before. A wrong delivery costs tokens in a child; a missing delivery in the person's own
conversation loses their words, which the product exists to prevent.

### 4. One reader, on macOS, from the kernel

The desktop app that sets the conversation variable was read only on macOS. There the kernel gives a
process of the same user its arguments and environment as one block (`sysctl` with `KERN_PROCARGS2`):
the argument count, the executable's path, padding, the arguments, then the environment, each word
ending in a NUL byte and the environment ending at an empty word. The reader takes names from the
environment words only, so an argument shaped like `NAME=value`, or a value that holds spaces, is not
read as a variable. A block with no environment words reads as unknown: the kernel shows none for
some processes (on this host, `/bin/sleep`, read 2026-12-14), and "none shown" is not "the marker is
absent". The block is parsed by a pure function and read through `ctypes`, which the standard
library provides. On any other system the environment reads as unknown, which by decision 3 changes
nothing; a reader for another system joins in the same function.

`CLAUDE_PID` was read in the hooks of both clients on this host and matched the client process (the
block of that id is the client's); the client's documentation, read 2026-12-13, does not list it. If
a later client drops it, the environment reads as unknown.

### 5. What was surveyed

`tool-survey` (2026-12-13) listed nothing that tells a nested Claude Code client from the one the host
started; the client's documentation offers `CLAUDECODE` and `CLAUDE_CODE_CHILD_SESSION` for the
processes a client starts, which this Change reads one level up, in the client's own process.

## Risks / Trade-offs

- **A client the host started with the marker in its environment** would no longer be served through
  the conversation. The documentation says only Claude Code's own subprocesses carry it; a host that
  set it would need the record to list the session's own id.
- **A client started deliberately inside a conversation is no longer served through it.** A person
  who runs `claude` from a tool of a desktop session and wants the record there lists that session's
  id, or narrows the record by scope.
- **One kernel read per hook call that only the conversation would decide.** One `sysctl` call pair,
  in place of the `ps` the first version ran (a median of 4.3 ms over ten reads, 2026-12-13).
- **Undocumented `CLAUDE_PID`.** By decision 3, a client that drops it is served as before.

## Independent review of this Change (12-14)

A session that had not seen the Change reviewed `bb536b9`, ran the suite in a copy and probed the
reader. Each finding and its answer:

1. **The delta added a requirement that contradicted the unchanged one.** The delta now modifies the
   requirement itself: the conversation id names a session in a client the host started, and the
   scenario of a conversation continued under a new session id says so.
2. **A process id in other digits (`²`) passed `isdigit()` and made `int()` raise out of the hook.**
   The id must be ASCII digits; a test holds it.
3. **`ps -E` shows no environment for some processes, and the reader then read the command line as
   if it were the environment.** The reader now reads the kernel's block (decision 4) and treats an
   empty environment as unknown.
4. **Words inside values and in the command line read as variable names.** The block separates words
   by NUL and arguments from environment by count; tests hold both cases.
5. **The live reader test depended on the interpreter running the suite.** It now starts its own
   child with a known environment and argument, and skips where the system shows no environment;
   the parsing is tested on built blocks.
6. **"Only delivery is wrong" was asserted, not shown.** The proposal now says what was read on this
   host and that by the code a child's end of turn could also read its record; a test shows it stores
   nothing now.
7. **No changelog entry.** The unreleased entry for `conversations` now says a client another client
   started is not served through it.
8. **The read ran also for an expired record or a session listed by its own id.** The guard now
   requires a record in force that lists the conversation and not the session; tests hold both.
