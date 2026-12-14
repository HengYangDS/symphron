## 1. The pin

- [ ] 1.1 Pin ETHOS 0.2.0-beta.15 in `.config/mise/config.toml` and regenerate `mise.lock`; done
      when every locked ETHOS archive names beta.15 on the three supported platforms and no other
      tool's entry changed.
- [ ] 1.2 Rebind the repository runtime to beta.15 through `ethos adopt --select-runtime`; done when
      `ethos status` reports beta.15 and records a rollback digest.
- [ ] 1.3 Check the repository on the new release; done when `mise install --locked` succeeds and
      `mise run check` passes with `ethos --version` reporting 0.2.0-beta.15.

## 2. Close

- [ ] 2.1 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
