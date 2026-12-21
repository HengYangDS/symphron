## Why

`ethos publish` pushes a release's branches and tag to the public peer; it creates no release page
there. Every release so far was given one by hand, but neither the `publication` specification nor
any tracked file says the page is needed, so a release can be published without one and nothing in
the repository names the gap. The 0.7.0 release was published that way and its page was added
afterwards.

## What Changes

- `publication` gains one requirement: each published release tag has a release page on the public
  peer that names the version, targets the release branch, carries the release's CHANGELOG section
  as its body and ships no assets.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: a published release has a release page on the public peer.

## Impact

The `publication` specification only. No source file, test, version or changelog entry changes.
