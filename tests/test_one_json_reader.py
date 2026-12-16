"""Every JSON text the product reads goes through the one bounded reader."""

import ast
import json
import unittest
from pathlib import Path

from test_record_in_force import Case

SRC = Path(__file__).resolve().parent.parent / "src" / "symphron"


class OneReader(unittest.TestCase):
    def test_no_module_outside_reading_calls_the_json_parser(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            if path.parent.name == "reading":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("loads", "load")
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "json"
                ):
                    offenders.append(f"{path.relative_to(SRC)}:{node.lineno}")
        self.assertEqual(offenders, [], "JSON parsed outside `reading`: " + ", ".join(offenders))


class DeepStatus(Case):
    def test_record_status_reports_a_record_whose_status_is_nested_too_deep(self):
        self.write_config(scope=[self.inside])
        status = self.home / "records" / "invented" / "status"
        status.mkdir(parents=True)
        (status / "s.json").write_text("[" * 1_000_000 + "]" * 1_000_000, encoding="utf-8")
        (status / "t.json").write_text(json.dumps({"state": "done"}), encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
