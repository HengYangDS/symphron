Every command here is light.

## 1. The check

- [x] 1.1 In `tests/test_record_status.py`, hold that the report lists a task and a constraint in
      force that lack their required fields, that a Plan naming `T-10` does not name `T-1`, that a
      Plan naming the item and a value beginning with `none` are present, and that a done item is
      not checked. Done when the tests fail because the report states no defects.
- [x] 1.2 In `src/symphron/conventions.toml`, declare `[body.required]` and `body.plan_label`.
      Done when 1.1's cases for the required fields can be answered from the data alone.
- [x] 1.3 In `src/symphron/record/view.py`, add `body_defects` over the items `parse_body`
      returns, and in `src/symphron/record/registry.py` pass it the parsed items so the body is
      read once. Done when 1.1 passes.
- [x] 1.4 In `src/symphron/cli.py`, state the defects in `record status`: the count and one line
      each, or `none`. Done when 1.1 passes and the suite passes.

## 2. Check

- [x] 2.1 Run the suite and `openspec validate --all --strict` on the lane's head. Done when both
      report pass.
- [x] 2.2 Run the full proof on the lane's head. Done when it reports proven.

## 3. Review

- [x] 3.1 Answer the independent review of the whole change before the archive. Done when each
      finding is answered in code, spec, design or docs, or declined with its reason, and the suite
      passes.
