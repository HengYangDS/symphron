## 1. Tests

- [x] 1.1 Expect `render_body` to keep a differing body under its content's name, to keep nothing
      when the body is missing or equal, and to leave the body when the copy cannot be written;
      expect the command to print the path; done when the tests fail before 2.1 and pass after.
- [x] 1.2 Expect the header sentence in the projection; done when the test fails before 2.2 and
      passes after.

## 2. Implementation and documents

- [x] 2.1 Keep the replaced body in `render_body` and report it in `symphron record render`.
- [x] 2.2 State in the projection's header how items are changed.
- [x] 2.3 Update the guides, the cases and `CHANGELOG.md`; done when the guide tests pass.

## 3. Verification

- [x] 3.1 Check the repository; done when the three commands of `mise run check` pass.
- [x] 3.2 Independent read-only review of the Change; done when each finding is answered in code or
      in the design.
