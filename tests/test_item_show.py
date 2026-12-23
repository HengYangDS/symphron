"""`symphron item show`: one item whole, so that nobody reads a long body for it."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import adopt

ITEM = """### T-1 · task · active

- Words: 「Go on.」
- Reading: The test of the last page is written next. Then the export.
- Carrier: notes.md
- Plan: none (no plan file)"""
BODY = f"### D-1 · decision · active\n\n- Words: 「No.」\n\n{ITEM}\n"


class ItemShow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, body = Path(folder.name) / "home", Path(folder.name) / "record.md"
        home.mkdir()
        body.write_text(BODY, encoding="utf-8")
        adopt(home / "records" / "invented", body, "2031-01-02T03:00:00Z")
        (home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{body}"\nscope = ["{folder.name}"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )
        patched = mock.patch.dict("os.environ", {"SYMPHRON_HOME": str(home)})
        patched.start()
        self.addCleanup(patched.stop)

    def run_cli(self, *more):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["item", "show", "--record", "invented", *more])
        return code, out.getvalue()

    def test_one_item_is_printed_as_the_body_writes_it(self):
        self.assertEqual(self.run_cli("--id", "T-1"), (0, f"symphron item show: ok\n{ITEM}\n"))
        code, out = self.run_cli("--id", "T-1", "--json")
        self.assertEqual((code, json.loads(out)["item"]), (0, ITEM))

    def test_an_item_the_record_does_not_hold_is_refused(self):
        code, out = self.run_cli("--id", "T-9")
        self.assertEqual(code, 1)
        self.assertIn("no item T-9 in the record", out)


if __name__ == "__main__":
    unittest.main()
