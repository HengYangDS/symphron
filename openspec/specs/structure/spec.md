# structure Specification

## Purpose

How the package's modules are arranged: one package per capability, every module inside exactly
one, and a capability's names reached through its package. So a reader finds what serves a part of
the product without tracing imports, and a new module has one place it belongs.

## Requirements

### Requirement: Every module belongs to one capability package

Every module under `src/symphron/` SHALL sit directly beside the command or inside exactly one
package named for the capability it serves: `reading`, `record`, `extraction`, `delivery`,
`install`, `screen`. Each such package's `__init__.py` SHALL declare, in `__all__`, at least one
name.

#### Scenario: A module is added outside every capability

- **WHEN** the suite runs after a module is added directly under `src/symphron/` that is not the
  command
- **THEN** the shape test fails and names the module

#### Scenario: A package declares nothing

- **WHEN** a capability package's `__init__.py` declares no name in `__all__`
- **THEN** the shape test fails and names the package

### Requirement: A capability's names are reached through its package

Code SHALL import a capability's public names from the package that carries it, and SHALL NOT
name a module inside a package by absolute import.

#### Scenario: A caller reaches into a package

- **WHEN** the suite runs after a file imports `from symphron.<package>.<module>`
- **THEN** the shape test fails and names the import
