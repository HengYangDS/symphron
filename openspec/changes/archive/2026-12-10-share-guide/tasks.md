## 1. The guide and the case

- [x] 1.1 Add `docs/en/guide.md` and `docs/zh/guide.md`: the problem, before and after, install from a release tag, the record and its configuration, daily use with the restatement convention, measuring the effect, uninstall and teams; done when both exist with no version named and every relative link resolving. (2026-12-10: both written; no version named, every relative link resolves under `tests/test_guide.py`.)
- [x] 1.2 Add `docs/en/case.md` and `docs/zh/case.md`: one invented instruction through a correction, a compaction and a switch of agent, with the projections at each step; done when the two languages hold the same files. (2026-12-10: both written; `docs/en` and `docs/zh` hold `case.md` and `guide.md`.)
- [x] 1.3 Shorten the README's install section to links to the two guides; done when the README links both and holds no `symphron install` command. (2026-12-10: the section is now "Install and use" with four links.)
- [x] 1.4 Add an `[Unreleased]` entry to `CHANGELOG.md` naming the guide and the case. (2026-12-10: one item under `Added`.)
- [x] 1.5 Add `docs/README.md`, `docs/en/README.md` and `docs/zh/README.md` as index pages linking what their folder holds, and give every document under `docs/` its registry metadata; done when the `docs-registry` gate passes. (2026-12-10: the three index pages and the metadata are in; the readiness gates pass.)

## 2. Keep them derived

- [x] 2.1 Add `tests/test_guide.py`: the same files in each language, the README's links, no version in a guide, relative links resolving, and every projection line of each case equal to what `project` prints for that case at that step; done when it passes and fails on a case with one projection line changed. (2026-12-10: eight tests pass; each step's block is compared whole and in order, an edited line and a block left out are each named, and the corrected step shows no reading.)

## 3. Close

- [x] 3.1 `openspec validate --all --strict` passes, the full suite passes, and the change is archived into `openspec/specs/`. (2026-12-10: 7 of 7 valid; 451 tests pass on the pinned interpreter; the archive is the next commit.)
