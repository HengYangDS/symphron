## Context

The public peer is the repository's only publication peer. `ethos publish` moves a release's
branches and tag to it and creates no release page. The page has been made by hand for each
release, and no tracked file required it.

## Goals / Non-Goals

**Goals:**

- Make the release page an accepted obligation of `publication`, so the release procedure reads it
  from the specification rather than from habit.

**Non-Goals:**

- Automating page creation, changing `ethos publish`, or adding CI that checks the page.

## Decisions

- Put the requirement in `publication`, which owns what is published and how a release is
  declared, rather than in a guide: guides name no version and describe installation, and a guide
  is not where a release obligation can be checked.
- State the page by its observable fields — the title `Symphron <version>`, neither draft nor
  prerelease, the release branch as target, the release's `CHANGELOG.md` section as body, and no
  attached assets — so a person or a tool can falsify it against the peer's release view.
- Name the specification as the owner and add no script: the step runs once per release by the
  release's operator, and a check against the forge would need network access and credentials
  outside the suite.

## Risks / Trade-offs

- The requirement has no executable check in the test suite; it is verified when a release is
  published by reading the peer's release view. If release pages are later checked automatically,
  that check belongs to the release procedure rather than to this specification.
