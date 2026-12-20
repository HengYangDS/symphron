## Why

A restatement binds to a reading version only when it carries a marker naming the entry and the
version. Agents forget the marker, write the wrong version, or shorten the convention until it
loses the marker; the person then has to read a projection that says "cannot be confirmed: no
marker names …" for an item whose reading the agent restated word for word. The approved product
design (§6.4) binds a restatement by its text: the agent writes the reading exactly as it stands
in the record, the computation finds the one version whose text it is, and a text that fits two
items binds neither and is listed as unresolved. The marker stays readable so that earlier
question-log rows keep the meaning they had.

## What Changes

- **Binding by text.** An unmarked restatement is logged as it is today, with no entry and no
  version. When the agreement state is computed, the restatement's body — its text after the
  restatement phrase and its colon — is compared, with whitespace collapsed, with the text of each
  entry's latest reading version written strictly before the restatement. If exactly one entry's
  latest version has that text, the restatement binds to that version like a marked one. If two or
  more entries' latest versions have it, it binds to none and is listed as unresolved. If none
  does, it binds to nothing.
- **Marked restatements keep their binding.** A restatement that carries a marker binds to the
  version the marker names, under the existing rule that its text holds the version's text.
- **Typed confirmations follow the bound version.** A confirming or rejecting message typed right
  after the turn's one restatement binds the version that restatement bound, whether by marker or
  by text.
- **Projection.** The projection shows a reading's computed state for every item; the
  "cannot be confirmed: no marker names …" form is gone.
- **Status.** `record status` reports the unresolved restatements: how many there are, and for
  each its message and the entries whose latest reading its text fits. A damaged ledger that keeps
  the state from being computed is reported as a fault line.
- **Convention text.** The restatement convention in both guides drops the marker and the version
  line: one item per message, the reading written as in the record, and confirmation never
  approves an action. The guides and the worked case use unmarked restatements.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: restatements without a marker bind by their text to the one entry whose latest reading
  has that text; ambiguous text binds none and is reported as unresolved; the projection no longer
  requires a nameable marker; `record status` reports unresolved restatements.

## Impact

Source: `record/state.py` (text binding, unresolved list, typed confirmation keyed on the bound
version), `record/view.py` (drop the marker restriction), `record/registry.py` and `cli.py`
(unresolved restatements in `record status`), `record/__init__.py` (exports). Tests: new
text-binding tests; updates to the projection test that expected the marker restriction and to the
guide tests that read the convention samples. Documentation: the record section of both guides and
both worked cases. Data: the question log, readings ledger and words ledger keep their format;
existing marked rows keep their meaning and unmarked rows logged earlier gain a binding when
their text matches.
