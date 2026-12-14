## 1. The pins

- [ ] 1.1 Pin Python 3.14.11 and uv 0.13.15 in `.config/mise/config.toml` and regenerate
      `mise.lock`; done when every locked entry for both tools names the new release on the three
      supported platforms and no other tool's entry changed.
- [ ] 1.2 Check the repository on the new tools; done when `mise install --locked` succeeds and
      `mise run check` passes on Python 3.14.11 with uv 0.13.15.

## 2. Close

- [ ] 2.1 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
