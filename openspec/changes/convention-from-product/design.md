# Design

## Context

`conventions.toml` holds the patterns and phrases the product matches: `marker`,
`approval_marker`, `restatement_phrases`, and the four answer lists of `[agreement]`. The guides
carry a hand-written convention block for agents that repeats some of them, and the install
command copies a reply-form file the person supplies into one marked block per carrier without
adding anything to it. `symphron convention` does not exist. The approved product design (§6.5)
makes the product the single owner of the agent-facing convention text: it is generated from the
conventions data, written into the reply-form block, and the guides reference it.

## Goals / Non-Goals

**Goals:**

- Generate the convention for agents from `conventions.toml`, so the phrases, marker forms and
  answers an agent reads and the ones the state computation accepts come from one place.
- Write the person's reply form followed by that convention as the reply-form block, and compare
  blocks and a named output style against the same combined text in `--check`.
- Print the convention with `symphron convention`, for the carrier Symphron does not write:
  Claude Code's output style.
- Replace the guides' hand-written convention block and habits with references to the generated
  text.

**Non-Goals:**

- Changing the ledger, record or question-log formats, or rewriting any existing block, record or
  agent configuration.
- Writing Claude Code's output style, or any host's own rule files.
- Changing what `state.py` accepts or how it computes agreement.
- Adding a host-level override of the convention; the data stays in the packaged
  `conventions.toml`.

## Decisions

**Where the text comes from.** `conventions.toml` gains a `[convention]` table of prose lines and
two marker forms, `question_form` and `approval_form`. The generator fills the lines'
placeholders — `{restatement_phrases}`, `{question_form}`, `{approval_form}`, `{words_label}` and
`{reading_label}` from `[body]`, and the four answer lists of `[agreement]` — from the same file and
joins the heading and the lines with blank lines.
The wording therefore lives with the data it names, and a phrase list or form changes in one edit
both what the product matches and what the agent reads. A test checks that each marker form,
with an invented identifier and version number filled in, matches its pattern.

**What the convention says.** The restatement form (one item per message, a restatement phrase
and a colon, then the reading exactly as in the body), when to restate, reading the whole item
before acting, one instruction per item, the question-control marker for a reading, the answers
that confirm, reject or skip a reading in the question control (in Claude Code only; a typed
confirmation is a next message that is one of the confirming phrases right after a single
restatement, and a typed rejecting phrase leaves the reading awaiting an answer), and the approval
question with its marker and answer list, with the rule that confirming a reading never approves an
action. The habits the guide listed as belonging in the
convention move into the generated text, so no agent-facing instruction is left hand-written in a
guide.

**The block.** `install --reply-form PATH` builds the block body as the reply form's text,
trimmed, a blank line, then the generated convention, trimmed. `_with_block` still writes it
between the markers, and the uninstall still removes the block whole. The plan's reply-form states
are unchanged.

**The check.** `--check --reply-form PATH` builds the same combined text from the file and
compares each block, and a named `--output-style`, with it: the reported source and block digests
are digests of the combined text. A block or output style holding only the reply form is reported
different, which is how a person learns to re-run the install or add the printed convention to
the output style.

**The command.** `symphron convention` prints the generated text to standard output and changes
nothing. It is the product output that the guides and host rule files point to.

## Alternatives considered

- **Derive the marker forms from the marker patterns.** Turning a regular expression back into the
  form an agent writes needs a small parser of its own and breaks on any change to the pattern's
  syntax. Declaring the form beside the pattern and testing that it matches keeps the data
  readable.
- **Keep the habits in the guide and generate only the phrases.** The guide would still tell the
  person to copy agent instructions by hand, which is what the design removes. The generated text
  carries them.
- **Compare the block with the reply form alone and check the convention separately.** Two
  comparisons for one block, and a block written by an older release would report matching while
  lacking the convention. One combined source keeps one digest pair per carrier.
- **A `--print-convention` flag on `install`.** The text is not an install operation and needs no
  home or state; a top-level command is the shorter thing for the guides and host files to name.

## Risks / Trade-offs

- **Existing blocks become "different" until re-applied.** A block written before this change
  holds only the reply form; `--check --reply-form PATH` reports it different from the combined
  source until the person runs the apply again. The fix is the existing install command, and no
  file changes without the person running it.
- **An output style holding only the reply form reports different.** The guide tells the person
  to put the printed convention in the output style beside the reply form; until then the check
  names both hashes.
- **Markers name identifiers of the form `body.item_id`.** An item heading whose identifier is
  outside that form is read like any other and its restatement binds by text, as the record spec
  states; the convention's marker forms name only identifiers the markers can match, which is what
  every item the product creates has.
- **The generated text is English.** The product's text is English and the phrases it lists
  include the Chinese ones from the data, so a Chinese-speaking person's agent reads the same
  text. The Chinese guide points to it rather than translating it, so there is one convention.
