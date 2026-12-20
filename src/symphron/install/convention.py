"""The convention for agents, generated from `conventions.toml`: the restatement phrases, the marker
forms an agent writes in a question and the answers that count, so the text an agent reads and the
phrases the product accepts come from one place."""

from __future__ import annotations

from ..extraction import conventions


def _words(values: list[str]) -> str:
    return ", ".join(values)


def convention_text(rules: dict | None = None) -> str:
    """The convention an agent is given: the heading, then each line of the `[convention]` table
    in order, with the phrase lists and marker forms filled from the same conventions data."""
    data = conventions() if rules is None else rules
    lines = data["convention"]
    fields = {
        "restatement_phrases": _words(data["restatement_phrases"]),
        "question_form": data["question_form"],
        "approval_form": data["approval_form"],
        "words_label": data["body"]["words_label"],
        "reading_label": data["body"]["reading_label"],
        **{
            name: _words(data["agreement"][name])
            for name in (
                "confirm_answers",
                "reject_answers",
                "no_change_answers",
                "approve_answers",
            )
        },
    }
    paragraphs = [lines["heading"]] + [
        text.format(**fields) for key, text in lines.items() if key != "heading"
    ]
    return "\n\n".join(paragraphs) + "\n"
