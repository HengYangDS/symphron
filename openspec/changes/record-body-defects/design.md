## Context

The body is the Markdown list the person and the agents keep. `parse_body` in
`record/view.py` reads it into `Item`s (id, level, state, fields) and `record status` reports the
count by state; it never says whether an item in force is complete. The owner-intent skill writes
each item with fields such as `Carrier`, `Plan`, `Held by` and `Answered by`, and its hook
(`turn-checks.py` in the notes repository) refuses a turn end while an item in force lacks one. That
hook's comment records the intent: symphron parses the same body for delivery and should report
these defects in `record status`, after which the hook's copy goes.

## Goals / Non-Goals

**Goals**

- `record status` names each item in force that lacks a field its level requires, and each whose
  Plan names a file that does not name the item.
- The required fields per level are data, beside the rest of the body grammar.

**Non-Goals**

- No refusal: delivery and the projection keep serving a body with defects.
- No check of items whose state is not projected (`done`, `replaced`, `withdrawn`).
- No new command or machine-readable report format.

## Decisions

### The required fields are conventions data

`[body.required]` in `conventions.toml` maps a level to the labels it must state, and
`body.plan_label` names the one required label whose value points at a file. The levels, states and
labels already live there; a mapping in code would be a second place to change.

### Presence, then one file check

For every required label, a missing field is a defect. The value `none …` counts as present: the
reason is written, not omitted. Only the Plan is read further: its first word, when it ends in
`.md`, is a path relative to the repository root above the body — the first ancestor holding
`.git`, else the body's own folder — and the file must contain the item's identifier as a whole
token. A file that cannot be read or decoded names nothing, an empty value is missing, and a Plan
whose first word does not end in `.md` names no file. This is the rule the hook applies today, kept
identical so the two answers agree while both exist.

### The report constructs defects where it already parses

`_report` already parses the body to count states; it now keeps those items and passes them to
`body_defects`, so the body is read once. `cli` only renders the list it is given, as it does the
item counts.

### The line is always present

The report states `body defects: none` when there are none. Silence would be indistinguishable from
a report that never checked, and the whole point is that a person can trust a clean line. When the
body cannot be read at all, the fault line stands where the defects line would, and no defects line
is printed: nothing was checked, and a `none` there would state the opposite.

## Risks / Trade-offs

- A body that writes a required field in bold (`- **Carrier** — …`) is not read into `Item.fields`;
  such an item would be reported as lacking it. Today's bodies write these fields in the plain
  `- Carrier: …` form (none of the 185 items in the notes repository's body uses the bold form), and
  the defect line would show the disagreement rather than hide it. Extending the grammar to bold
  non-grammar labels is a separate change when a body needs it.
- Reading a Plan file on every `record status` adds one file read per item with a Plan. The body is
  a person's own list, read by a person's own command; this is not a hot path.
