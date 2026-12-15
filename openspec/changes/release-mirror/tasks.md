## 1. The release binding

- [x] 1.1 Declare `[release] mirror = "accepted_ff"` and name `main` and `dev` under
      `[protected_refs]` in `.ethos/release.toml`; done when the file reads as `dmgr`'s does and
      `ethos status --root` still reports `pass`.
- [x] 1.2 Pass the full proof of this change's head; done when `ethos prove --full` reports
      `proven`.
