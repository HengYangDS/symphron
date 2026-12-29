## 1. Fix the buttons control without a question

- [x] 1.1 Replace the sixth-audit test that expects `UnknownFormat` for `wrap_up` with actions and
      no question by a test that reads the call, records no question and no offer, and keeps the
      following message that equals a label as the person's own words; done when the test fails on
      the current code and passes after the fix, and `python3.14 -m unittest discover -s tests`
      passes.
