"""`item show` reads its item from the ledger, and a field label is judged by the body grammar's
label rule rather than by rendering and parsing a body back."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import Ledgers, adopt

ITEM = """### T-1 · task · active

- Words: 「Go on.」
- Reading: The test of the last page is written next. Then the export.
- Carrier: notes.md
- Plan: none (no plan file)"""
BODY = f"{ITEM}\n"


class ItemShowLabel(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, body = Path(folder.name) / "home", Path(folder.name) / "record.md"
        home.mkdir()
        body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(home / "records" / "invented")
        adopt(self.ledgers, body, "2031-01-02T03:00:00Z")
        (home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{body}"\nscope = ["{folder.name}"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )
        patched = mock.patch.dict("os.environ", {"SYMPHRON_HOME": str(home)})
        patched.start()
        self.addCleanup(patched.stop)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def test_show_reads_the_item_from_the_ledger(self):
        with mock.patch("symphron.record.view.parse_body", side_effect=AssertionError("parsed")):
            code, out = self.run_cli("item", "show", "--record", "invented", "--id", "T-1")
        self.assertEqual(code, 0, out)
        self.assertIn(ITEM, out)

    def test_a_label_is_judged_by_the_grammar_rule(self):
        with mock.patch("symphron.record.view.parse_body", side_effect=AssertionError("parsed")):
            code, out = self.run_cli(
                "item", "change", "--record", "invented", "--id", "T-1", "--field", "Notes=hi"
            )
        self.assertEqual(code, 0, out)

    def test_a_label_the_grammar_would_cut_is_refused(self):
        code, out = self.run_cli(
            "item", "change", "--record", "invented", "--id", "T-1",
            "--field", "Notes of mine=hi",
        )  # fmt: skip
        self.assertNotEqual(code, 0)
        self.assertIn("must read back unchanged", out)


if __name__ == "__main__":
    unittest.main()
