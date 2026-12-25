"""The hook events each agent answers, stated once: what the installer writes into the agent's
configuration, what the hook reads, what the classifier counts as a turn end and what the hook
error reply names."""

from __future__ import annotations

from dataclasses import dataclass

# The session-start sources after which no earlier projection stands, with the word that says so.
# A `startup` session receives the projection with its first prompt; either kind of start outside
# every scope gets the one line naming the directory. Codex opens a new thread for a clear, whose
# first prompt receives the projection, so its entry leaves `clear` out.
PROJECTED_STARTS = {
    "resume": "resumed",
    "clear": "cleared",
    "compact": "compacted",
    "fork": "forked",
}
ALL_START_SOURCES = ("startup", "resume", "compact", "fork", "clear")


@dataclass(frozen=True)
class AgentEvents:
    """The events one agent's hook answers: its session start when the client has one, the prompt
    events that bring the person's message, the events at which a turn's update runs, and the
    start sources its installed start entry matches."""

    start: str | None
    prompts: tuple[str, ...]
    updates: tuple[str, ...]
    start_sources: tuple[str, ...] = ()


# A turn ends well, in an error or by an interruption, and each client states each by its own event.
# Hermes has no session-start event: its first `pre_llm_call` is the session's start, and
# `on_session_end` ends every turn of Hermes where `post_llm_call` before it only one with an answer.
EVENTS = {
    "claude-code": AgentEvents(
        "SessionStart",
        ("UserPromptSubmit",),
        ("Stop", "StopFailure", "Interrupt"),
        ALL_START_SOURCES,
    ),
    "codex": AgentEvents(
        "SessionStart",
        ("UserPromptSubmit",),
        ("Stop", "Interrupt"),
        ("startup", "resume", "compact", "fork"),
    ),
    "hermes": AgentEvents(
        None,
        ("pre_llm_call",),
        ("post_llm_call", "on_session_end"),
    ),
}
