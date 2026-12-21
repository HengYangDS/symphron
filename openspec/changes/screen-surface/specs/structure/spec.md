## MODIFIED Requirements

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
