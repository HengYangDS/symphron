## Why

The package keeps seventeen modules in one folder: the command, the hook entry, three agents'
session readers and the primitives they share, the question log, the record's ledgers, the
agreement state, the projection, the installation and its helpers. Nothing in the layout says
which module serves which part of the product, so the map has to be derived from imports, and a
new module lands wherever there is room. Physical structure should carry the meaning; a flat
folder carries none.

## What Changes

- Group the modules into one package per capability: `reading`, `record`, `extraction`,
  `delivery`, `install`. `cli.py` stays the process entry above them.
- Re-export each package's public names from its `__init__.py`, so a caller names a capability
  rather than a file inside it.
- Keep every module's name and body: this change moves files and rewrites imports, nothing else.
- Add one shape test that fails when a module sits outside the declared capabilities, a package
  holds nothing but its `__init__.py`, or a caller reaches into a package's module by absolute
  import.

## Capabilities

### New Capabilities

- `structure`: how the package's modules are arranged, and how a caller reaches a capability's
  names.

### Modified Capabilities

None. No product behavior changes: every scenario in the existing specs holds as it did.

## Impact

Every intra-package import in `src` and `tests`, and the two lazy imports in `cli.py`. `reading`
becomes a package whose `__init__.py` is the module's present body. No dependency, no record
format, no command-line change, no release.
