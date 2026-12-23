## 1. The projection

- [x] 1.1 Expect one line for each item with words, reading and only unusual states, grouped by level,
      without notes, hash or links to items not shown; done when the tests fail before and pass after.
- [x] 1.2 Expect items whose words do not tell to keep their reading, and readings to go before items;
      done when the tests fail before and pass after.
- [x] 1.3 Print one item whole with `symphron item show`; done when its tests pass.

## 2. The delivery

- [x] 2.1 Expect the lines around the projection to say only what is not ordinary.
- [x] 2.2 Expect a waiting message to be listed once, with the command filled in.
- [x] 2.3 Expect no word of a lapse for a message that arrives during a turn, and one for a turn that
      ended without an update.
- [x] 2.4 Expect messages that a projection had no room for at the next prompt; done when the test fails
      before and passes after.
- [x] 2.5 Expect a prompt that names a directory above the session's to select nothing more; done when the
      test fails before and passes after.

## 3. Documents and measurement

- [x] 3.1 Bring guides, cases and `CHANGELOG.md` in line; done when the guide tests pass.
- [x] 3.2 Measure a large real record before and after at the same budget; done when no item is left out
      that was shown before and more items keep their reading.
- [x] 3.3 Ask a small model the same questions about the old and the new text of an invented record; done
      when the new text brings no wrong answer that the old one does not.

## 4. Verification

- [ ] 4.1 Check the repository; done when the three commands of `mise run check` pass.
- [ ] 4.2 Independent read-only review of the Change; done when each finding is answered in code or in
      the design.
