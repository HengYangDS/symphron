## Why

The record is in place (words, question log, readings, agreement state) but nothing yet puts it in front of an agent. A pilot hook outside this repository projects a hand-kept Markdown list on every prompt; it cuts items silently when the list outgrows its budget (it cut the owner's open questions twice on 2026-11-20), and it cannot tell a quoted word that the person really said from one the agent typed. The agreed form (notes, `product-form-v3.md` 3.1 and 5.5) makes the view generator the core piece: one record, shown to the agent in two columns, "basis" and "to confirm".

## What Changes

- Read a record body: the Markdown list the agents and the person keep (`### <ID> · <level> · <state>` headings, `- Label: value` fields, words quoted in 「」), with its format version.
- Keep each item's reading as a version in the readings ledger: a changed reading text is a new version; an unchanged one adds nothing.
- Check every quote against the words ledger: a quote counts as the person's words only when it is a verbatim part of a stored message of their own words or a control reply. Other quotes are shown as unverified.
- Project the record for an agent within a character budget: a header naming the body and its hash; a "basis" column (verified quotes, confirmed readings) and a "to confirm" column (other readings with their state, unverified quotes). Items of the levels the conventions list as never cut (by default the person's open questions and the decisions not to reopen) are kept; others lose their reading line first, then are cut, and the header says how many.

## Capabilities

### New Capabilities

None: the projection extends the `record` capability, which already exists.

### Modified Capabilities

- `record`: the body and the agent projection.

## Impact

New module `view.py`; the body grammar's labels, the never-cut classes and the budget are data in `conventions.toml`. The pilot hook is not changed here; it is replaced when delivery is installed.

Out of scope: the person's one-page list, the team view, topic detection by working directory, installing hooks.
