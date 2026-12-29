## 1. Resume an update killed while reading

- [x] 1.1 Add a test in `tests/test_delivery_edges.py` where a first update is killed while
      reading its transcript and a later update of the record from another session stores that
      session's words; done when the test fails on the current code and passes after the change,
      and `python3.14 -m unittest discover -s tests` passes.
