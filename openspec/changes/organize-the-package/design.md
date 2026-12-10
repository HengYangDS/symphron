## Context

`src/symphron/` holds seventeen modules in one folder beside the command. They serve five
different parts of the product — reading JSON, reading agents' session records, the record and
the state computed from it, the hook entry, the installation — and nothing in the layout says
so. A reader has to trace imports to learn the map, and a new module lands wherever there is
room. The product is small enough that this has cost nothing yet, which is why it has gone
unfixed.

## Goals / Non-Goals

**Goals.** One package per capability, named with the same words the repository's specs use.
Every module inside exactly one package. A caller names a capability, not a file inside it. One
test that fails when any of this slips.

**Non-Goals.** No behavior change, no rename, no dependency, no record format, no command-line
change, no release. No layering rule beyond the imports that exist: the repository declares no
`import-linter` contract and this change adds none. No ETHOS rule about layouts; whether the base
should require one of every governed repository is a separate decision, put to ETHOS's owner.

## Decisions

### Group by capability, and let the specs name the groups

The repository's specs already name the parts of the product: `reading`, `record`, `extraction`,
`delivery`, `install`. The package takes the same five names for its five packages, so a reader can
hold one list instead of two. `cli.py` stays directly under `src/symphron/`: it is the process
entry, not a capability.

### Move only; rename nothing

Every module keeps its name and body. A pure move is provable: the diff of each file against its
old self is empty, so a reviewer checks the grouping and the import lines, not a rewrite. The cost
is two redundant paths, `symphron/record/record.py` and `symphron/install/install.py`; the gain is
that no behavior can hide inside a rename.

### A package re-exports its public names

Each `__init__.py` imports the names its capability offers and declares them in `__all__`, so
callers write `from symphron.record import append, entries` rather than naming the module inside.
`reading` keeps its body in its `__init__.py` and declares `__all__` like the rest, so one rule
covers all five. A module path becomes an implementation detail, and a later split inside a
package needs no caller change.

### The dependency direction is the present one

`reading` is a leaf; `extraction` uses it; `record` uses both; `delivery` uses all three; `install`
uses `reading` and its own helpers. The move keeps every arrow pointing the same way, so it adds no
cycle.

### One test guards the arrangement

The rule is only worth what checks it, so the change adds `tests/test_package_shape.py`: it reads
the directory, and fails when a module sits directly under `src/symphron/` and is not `cli.py`,
when a capability package declares no name in `__all__`, when a package exists that no capability
names, or when `src` or `tests` import `symphron.<package>.<module>` by absolute name. The test is
the gate; no new tool, no new command.

## Risks / Trade-offs

- The wheel must still carry every subpackage. `pyproject.toml` names `src/symphron` as the
  package source; the move is checked by building the wheel in the suite's packaging test, and a
  package that the wheel omits fails there.
- A test that patches a private name now writes the module path (`symphron.delivery.hook.…`),
  which the shape test does not forbid because it matches imports, not strings. The four such
  patches were rewritten and read by the suite.
- Import cost: importing one package loads its members. Every package is small and the product is a
  command-line tool, so the cost is milliseconds.
- A future capability must be added to the test's list as well as to the directory, which is a
  second place to remember; the alternative — deriving the list from the directory — would accept
  any name and check nothing.

## Migration

None. Imports inside the package changed; the installed command, the record files and the
configuration each agent reads are untouched. A caller outside the repository would have had to
import `symphron.<module>`; the package's public names are re-exported, and `symphron.cli` is
unchanged, but the old module paths are gone in the source tree. No release carries this change
until one is cut.
