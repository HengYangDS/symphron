## 1. Fix record configuration reading and extension

- [x] 1.1 `record extend` finds the named record when another table, such as `[judge]`, follows it;
      done when a test extends such a record and only its `until` line changes.
- [x] 1.2 An expired record no longer reserves its session and conversation ids against a record in
      force; done when a test shows the pair accepted when one record is expired and refused when
      both are in force, and `record init` refuses an id a record in force lists under either kind.
- [x] 1.3 `record extend` accepts today's date; done when a test extends to today and the status
      reports the record in force.
- [x] 1.4 A `~user` path that cannot be expanded stops with the command's fault in record
      configuration, the `[judge]` command, `record init --body` and `record init --scope`, and a
      payload working directory names no folder; done when each test gets that result.

## 2. Fix record declaration and reporting

- [x] 2.1 `record init` reports an unreadable body and an unencodable declaration as its fault and
      leaves no configuration or ledger folder; done when both tests pass.
- [x] 2.2 A Plan stating `T-1A`, `T-1_old` or `X-T-1` does not name `T-1`; done when `record
      status` lists the defect for all three.
- [x] 2.3 `record status` reads each record's delivery log once; done when a test with several
      entries gets the last delivery and every carrier from one read.

## 3. Verify the change

- [x] 3.1 The full test suite, static check and format check pass; done when each reports success.
