## Context

ETHOS refuses a private-class network address in shared content, commit messages and tag messages
(`paradigm.toml`'s `private_address`). That pattern names address classes: RFC 1918 and RFC 4193
literals, and names under `.local`, `.internal`, `.lan` and `.home.arpa`. The Change that set it,
`2026-11-05-peer-address-boundary`, puts "an exact check of named peer hosts and project paths" in
its non-goals. A forge's subgroup path therefore passes every gate.

Read in this repository on 2026-12-10: `README.md` line 7 gives the GitHub URL and, "in its
organization, at `dig/misc/tools/agent-collaboration/symphron` on GitLab"; `.ethos/release.toml`
declares `gitlab` and `github` by remote name only; the peer's URL exists only in `.git/config`,
which Git does not track, and the local attestation ref that names it is not pushed to either peer.

## Goals / Non-Goals

**Goals**

- The public distribution page names only locations its readers can open.
- An internal reader still finds the GitLab peer without a path in shared content.

**Non-Goals**

- Changing ETHOS's paradigm rule, or proposing the base-layer obligation that would cover a forge
  path. That proposal belongs to ETHOS and is put to it separately.
- Editing archived Change files, which record what was decided then.
- Moving or renaming the GitLab project.

## Decisions

1. **The README states the public repository only.** A public page serves readers who cannot open
   the organization's GitLab. The one location it can offer them is the GitHub repository, which
   publishes every release the README points at.
2. **The peer stays declared, not located.** `.ethos/release.toml` names `gitlab` by remote name,
   which is what ETHOS reads; the address lives in `.git/config`. A reader who clones from GitLab
   already has the remote, and the organization's own index is the place to publish a location.
3. **Archived Changes are not rewritten.** The base layer counts history as disclosed and refuses
   new leaks; the archive keeps what the 2026-12-09 Change decided.

## Risks / Trade-offs

- **A reader who needs the GitLab page no longer finds it in the README.** The declaration and the
  Git remote still name the peer; anyone who needs the page asks the organization, and nothing in
  this repository hides the peer from the tools that publish to it.
