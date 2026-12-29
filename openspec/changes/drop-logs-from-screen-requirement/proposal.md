## Why

`retire-logging-and-residuals` retired the structured-logging requirement and deleted
`screen/logs.py`, but the screen specification's requirement "Only the screen package writes the
screen" still says "Screen output and logs SHALL be written only by the `screen` capability
package". No logs remain.

## What Changes

- The `Only the screen package writes the screen` requirement drops "and logs" from its rule.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `screen`: the screen-package requirement names only screen output, not logs.

## Impact

`openspec/specs/screen/spec.md` only.
