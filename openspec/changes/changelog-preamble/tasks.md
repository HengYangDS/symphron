Every command here is light.

## 1. The preamble

- [ ] 1.1 In `CHANGELOG.md`, place the sentence ETHOS declares in the preamble, keeping what the
      file already states about itself (design decision 1). Done when the ETHOS 0.2.0-beta.14
      checker `ethos.repository.release.changelog.preamble_errors` reads this file without an error.
- [ ] 1.2 Confirm no released entry changed: the diff shows changes above the first entry heading
      only (design decision 2).

## 2. Check

- [ ] 2.1 Run the repository's check `mise run check` on the lane's head, under a host ticket when
      it keeps more than two cores busy, and record the result here. Done when it passes.
