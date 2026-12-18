## Why

The owner's shared rules (2026-12-19) require that tests state the valid contract
positively: the complete accepted set by equality — an exact closed set, a precise
allowlist, a positive equality or a declarative list. A test that stacks assertions that
an old name, key, file, configuration or output form is absent is a reverse patch and is
forbidden; a refusal or security boundary is stated as a positive contract over the inputs
it refuses. A read-only classification of the 220 negative assertions under `tests/` found
42 reverse patches, six checks that can never fail, and boundary checks that assert one
absence where an equality is a line away.

## What Changes

- Each reverse patch is replaced by the exact value or closed set the code accepts now: the
  usage line, the delivery log's field set, the packaging keys, the configuration text after
  uninstall, the fix sentence, the projected line.
- The six checks that can never fail are replaced: a capitalised message the source never
  prints, and five `Traceback` checks on commands that run in-process, where an exception
  raises instead of printing.
- Refusal checks that only assert a non-zero exit status assert the declared status, and
  redaction checks that only assert a secret is absent assert the stored text exactly.
- Negative assertions that state the product's own accepted absence (a plain reply is not
  logged, an unlisted session receives nothing) stay, each already asserting the exact
  result.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: the tests state accepted behavior; no specification changes.

## Impact

Files under `tests/` only. No source, specification, documentation or package metadata
changes.
