## 1. The pin and the declaration

- [ ] 1.1 Pin ETHOS 0.2.0-beta.18 in `.config/mise/config.toml` and regenerate `mise.lock`; done
      when every locked ETHOS archive names beta.18 on the three supported platforms and no other
      tool's entry changed.
- [ ] 1.2 Install the locked toolchain and declare `[screen] modules = ["src/symphron/screen/"]`
      in `.ethos/profile.toml`; done when `mise install --locked` succeeds and the profile is valid
      on beta.18.
- [ ] 1.3 Rebind the repository runtime to beta.18 through the product's own activation route;
      done when `ethos status` reports beta.18 and records a rollback digest.
- [ ] 1.4 Check the repository on the new release; done when `mise run check` passes with
      `ethos --version` reporting 0.2.0-beta.18 and `ethos status` reports no required gap.

## 2. Close

- [ ] 2.1 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
