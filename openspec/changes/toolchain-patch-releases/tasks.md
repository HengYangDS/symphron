## 1. The pins

- [x] 1.1 Pin Python 3.14.11 and uv 0.13.15 in `.config/mise/config.toml` and regenerate
      `mise.lock`; done when every locked entry for both tools names the new release on the three
      supported platforms and no other tool's entry changed. (2026-12-14: `mise lock` rewrote only
      the python and uv entries, on `linux-arm64`, `linux-x64` and `macos-arm64`; Python comes from
      python-build-standalone 20261211.)
- [x] 1.2 Check the repository on the new tools; done when `mise install --locked` succeeds and
      `mise run check` passes on Python 3.14.11 with uv 0.13.15. (2026-12-14: both pass; `uv.lock`
      unchanged, 635 tests, `openspec validate --all --strict` 9 of 9.)

## 2. Close

- [x] 2.1 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
      (2026-12-14: `cbb9f46` proven, admitted 10:12:50, released 10:13:56.)
