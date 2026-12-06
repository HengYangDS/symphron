## Context

Codex loads lifecycle hooks from an enabled plugin and skips them until the person has reviewed and trusted them. Which manifest it reads for a plugin's hooks depends on the client version.

## Goals / Non-Goals

**Goals:** report at each moment the client offers a hook, in one line, which lifecycle event ran, and log it, so delivery is seen on every prompt, after a resume and after a compaction; judge "installed" by the client's own hook listing, not by its plugin listing; keep the hook from blocking a turn.

**Non-Goals:** reading a root `plugin.json` until a client is seen to read it; any assumption about what the model does with what it reads; a fallback when a later client stops reading the compatibility manifest, which fails visibly through the install check instead.

## Decisions

- **The plugin carries the compatibility manifest `.codex-plugin/plugin.json` with a `hooks` field.** Observed with Codex 0.170.0 in empty scratch homes: with this manifest the client's own hook listing shows the two hooks as untrusted; with a root `plugin.json`, with or without `extensions.com.openai.hooks`, it shows none. The published documentation describes the root manifest as the portable form; it is added when a client is seen to read it.
- **"Installed" is judged by the client's hook listing, not by the plugin listing.** The plugin listing reported the first install as installed and enabled while no hook was loaded.
- **The hook reads its enabled directories from the person's own folder**, because the plugin's data directory is not known before the hook first runs.

## Risks / Trade-offs

- A later client may stop reading the compatibility manifest → the install check fails visibly, because it asks the client which hooks it sees.
