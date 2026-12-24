"""The package ships every file it reads at run time, so that an installed copy has them."""

import io
import json
import re
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fnmatch import fnmatch
from importlib import metadata
from pathlib import Path
from unittest import mock

from symphron.cli import main

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "symphron"


def _project() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


class Packaging(unittest.TestCase):
    def test_the_wheel_takes_the_whole_package_directory(self):
        project = _project()
        self.assertEqual(project["build-system"]["build-backend"], "hatchling.build")
        # the whole build table: one package directory and no setting that narrows it
        self.assertEqual(
            project["tool"]["hatch"]["build"],
            {"targets": {"wheel": {"packages": ["src/symphron"]}}},
        )

    def test_the_wheel_takes_every_data_file(self):
        # hatchling leaves out what the repository ignores; the data files the package holds are
        # the whole list below, and they are the same files the ignore lines leave.
        patterns = [
            line.strip().rstrip("/")
            for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
        data = sorted(
            p.relative_to(PACKAGE)
            for p in PACKAGE.rglob("*")
            if p.is_file() and p.suffix not in (".py", ".pyc") and "__pycache__" not in p.parts
        )
        self.assertEqual(
            data,
            [
                Path("conventions.toml"),
                Path("criteria/claude-code.toml"),
                Path("criteria/codex.toml"),
                Path("criteria/hermes.toml"),
                Path("gitleaks-rules.toml"),
                Path("skills/symphron-closeout/SKILL.md"),
                Path("skills/symphron-record/SKILL.md"),
            ],
        )
        taken = [
            name
            for name in data
            if not any(
                fnmatch(part, pattern)
                for part in (*name.parts, name.as_posix())
                for pattern in patterns
            )
        ]
        self.assertEqual(taken, data)

    def test_the_command_is_declared(self):
        self.assertEqual(_project()["project"]["scripts"], {"symphron": "symphron.cli:main"})

    def test_the_version_is_written_only_in_the_version_file(self):
        project = _project()
        # the version is the one dynamic field (PEP 621: a dynamic field has no static value),
        # and hatch reads it from the version file alone
        self.assertEqual(project["project"]["dynamic"], ["version"])
        static = set(project["project"]) - {"dynamic"}
        self.assertEqual(static & set(project["project"]["dynamic"]), set())
        source = project.get("tool", {}).get("hatch", {}).get("version", {})
        self.assertEqual(source.get("path"), "VERSION")
        text = (ROOT / "VERSION").read_text(encoding="utf-8")
        # hatchling's regex source searches the file with re.MULTILINE.
        found = re.search(source.get("pattern", "(?!)"), text, flags=re.MULTILINE)
        self.assertIsNotNone(found)
        # The release tooling reads VERSION as the version and one newline, nothing else.
        self.assertEqual(text, found.group("version") + "\n")

    def test_the_lockfile_entry_of_the_project_holds_its_source_and_no_version(self):
        lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
        entry = next(p for p in lock["package"] if p["name"] == "symphron")
        self.assertEqual(set(entry), {"name", "source", "dev-dependencies", "metadata"})


class Version(unittest.TestCase):
    """`symphron --version` states the release it was installed from, as its metadata says."""

    def run_version(self) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--version"])
        return code, out.getvalue(), err.getvalue()

    def test_an_installed_command_names_its_release(self):
        with mock.patch("importlib.metadata.version", return_value="9.8.7") as version:
            code, out, err = self.run_version()
        version.assert_called_once_with("symphron")
        self.assertEqual((code, out, err), (0, "symphron 9.8.7\n", ""))

    def test_a_command_not_installed_says_its_version_is_unknown(self):
        missing = metadata.PackageNotFoundError("symphron")
        with mock.patch("importlib.metadata.version", side_effect=missing):
            code, out, err = self.run_version()
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith("symphron --version: refused\n"), out)
        self.assertIn("version unknown", out)
        self.assertIn("not installed as a package", out)

    def test_the_json_document_carries_the_version(self):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch("importlib.metadata.version", return_value="9.8.7"),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(["--version", "--json"])
        self.assertEqual((code, err.getvalue()), (0, ""))
        document = json.loads(out.getvalue())
        self.assertEqual(list(document), ["schema_version", "ok", "state", "command", "version"])
        self.assertEqual(document["state"], "ok")
        self.assertEqual(document["version"], "9.8.7")

    def test_the_usage_names_the_flag(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = main(["-V"])
        self.assertEqual(code, 2)
        self.assertIn("symphron --version", out.getvalue())


if __name__ == "__main__":
    unittest.main()
