## Why

The convention an agent follows — how it restates a reading, how it names an item and version in a
question, which answers confirm, reject or skip a reading, and how it asks for approval — is
written by hand in both guides. The phrases and markers in that text must be exactly the ones
`conventions.toml` holds and the state computation matches; a hand-written copy drifts, and the
person has to paste it into each agent's instruction file. The approved product design (§6.5)
generates the convention from the conventions data, writes it into the `install --reply-form`
block, and has the guides reference the product's text.

## What Changes

- **One generated convention.** Symphron generates the convention for agents from
  `conventions.toml`: the restatement phrases, the question-control marker forms, the answers that
  confirm, reject, skip or approve, and the habits the agent follows with the record (restate when
  the reading could change what it does, read the whole item before acting, one instruction per
  item).
- **The block holds the reply form and the convention.** With `--reply-form PATH` an apply writes
  the person's reply form followed by the generated convention as one marked block; `--check`
  compares each block, and a named output style, with that combined text.
- **The convention is printable.** `symphron convention` prints the generated text, for Claude
  Code's output style, which Symphron does not write.
- **Guides reference the product.** Both guides drop their hand-written convention block and
  habits and point to the generated text; the case's restatement and question lines stay tied to
  the phrases and form the conventions data gives.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the reply-form block carries the person's reply form followed by the convention
  generated from the conventions; the check compares blocks and a named output style with that
  text; `symphron convention` prints the generated convention.

## Impact

Source: `conventions.toml` (the convention lines and marker forms), a new `install/convention.py`,
`install/install.py` (the block body), `install/check.py` (the comparison source), `cli.py`
(`symphron convention` and its usage line). Tests: new convention tests, install and check tests
for the block body, guide and usage tests. Documentation: both guides. No ledger format, record
format or block marker changes.
