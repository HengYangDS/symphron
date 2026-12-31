## 1. Refresh the uv lock

- [x] 1.1 Run `uv lock --upgrade` in the lane and confirm `uv.lock` moves only coverage 7.18.0 → 7.18.1; done when `git diff --stat` shows `uv.lock` only.
- [x] 1.2 Run the repository's check command and proof as its governance declares; done when the checks pass on the lane head.
