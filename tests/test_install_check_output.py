"""The lines `install --check` prints for a record: what a healthy one shows, and a faulted one."""

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import Ledgers, adopt

BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
"""


class CheckOutput(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.state, self.body = root / "home", root / "state", root / "invented.md"
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.state.mkdir()
        (self.state / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.home}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        adopt(Ledgers(self.state / "records" / "invented"), self.body, "2026-12-19T08:00:00Z")

    def tearDown(self):
        self.folder.cleanup()

    def record_line(self):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.state)}),
            mock.patch("symphron.cli.Path.home", return_value=self.home),
            redirect_stdout(out),
        ):
            self.assertEqual(main(["install", "--check"]), 0)
        return next(
            line for line in out.getvalue().splitlines() if line.startswith("record invented")
        )

    def test_a_record_in_force_prints_its_items_its_expiry_and_its_hash(self):
        digest = hashlib.sha256(self.body.read_bytes()).hexdigest()
        self.assertEqual(
            self.record_line().split("record invented", 1)[1].strip(),
            f"1 items; in force; body sha256:{digest}; scope {self.home.resolve()}",
        )

    def test_a_record_whose_body_is_gone_prints_its_fault(self):
        self.body.unlink()
        self.assertIn("cannot be read", self.record_line())
