## 1. The report

- [x] 1.1 Write the failing tests first: `check` returns `records` equal to the state folder, the Hermes agent carries `hook_host: gateway` in both the present and absent case, and `install --check` prints the folder and the gateway. Done when the three fail for the missing key and text.
- [x] 1.2 Return `records` and the Hermes `hook_host` from `check()`, print `records: …` and one Hermes gateway line in `_install_lines`, and add the Install section to `README.md`; done when the suite passes with mise's python and the printed report on this host shows both.

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
