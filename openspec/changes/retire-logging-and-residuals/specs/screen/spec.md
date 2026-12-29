## REMOVED Requirements

### Requirement: Diagnostics are structured logs on standard error

**Reason**: No product code writes a diagnostic record; the logger exists for its tests alone, and the requirement names a form nothing uses.
**Migration**: None. A future need for diagnostics adds the logger and its requirement in its own change.
