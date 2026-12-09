## 1. The writer

- [x] 1.1 Write failing tests for every scenario of the delta, on invented configuration files in temporary homes; done when each fails because the writer is missing.
- [x] 1.2 Implement the line editor over the `hooks:` block and wire Hermes into plan, apply, uninstall and check; done when the whole suite passes.
- [x] 1.3 Run the plan against this host (read-only) and read it against `~/.hermes/config.yaml`; done when the plan changes no file and names Hermes's two entries.

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
