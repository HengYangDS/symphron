## 1. The declaration and the first version

- [ ] 1.1 Add `.ethos/release.toml` declaring the GitLab and GitHub peers and protecting tags matching `v*`; done when `ethos status` names no publication-topology gap and `ethos publish --ref refs/heads/dev --probe-remote` derives a request instead of `publication_peers_missing`.
- [ ] 1.2 Set `VERSION` and `pyproject.toml` to `0.1.0` and record the first release in `CHANGELOG.md`; done when the two files agree and `openspec validate` passes.
- [ ] 1.3 Replace the README sentence that nothing is published under this name with where the repository is published; done when the README names both forges.
- [ ] 1.4 Land this change, publish `dev` to both peers, release `0.1.0`, and publish the `v0.1.0` tag; done when both forges show `dev` at the landed head and the tag, read back from each remote.
