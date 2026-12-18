## 1. Test corrections

- [x] 1.1 Add an assertion to `test_an_offer_with_an_unlabeled_option_is_kept_in_the_cursor`
      so it fails when `cursor.as_dict()` stops returning a JSON-serialisable dict; done when
      the test has an `assertEqual` or `assertIsInstance` on `json.dumps`'s return value.
- [x] 1.2 Add a test for `store_questions` where a stored redacted question's text does not
      match on re-read, so it is treated as new; done when the test fails without the
      `matches()` branch and passes with it.

## 2. Verification

- [x] 2.1 Run the suite, ruff check and format, strict OpenSpec validation and the format
      check; done when all pass.
