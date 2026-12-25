"""The package's shape: one package per capability, every module inside one, and names reached
through the package rather than through a module inside it."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "symphron"

CAPABILITIES = {"reading", "record", "extraction", "delivery", "install", "screen"}
BESIDE_THE_COMMAND = {"cli.py"}
SCREEN_WRITES = re.compile(
    r"(?<![\w.])(?:builtins\.)?print\s*\("
    r"|sys\.(?:stdout|stderr)(?:\.buffer)?\.write\s*\("
    r"|sys\.__(?:stdout|stderr)__(?:\.buffer)?\.write\s*\("
    r"|logging\.basicConfig\s*\(|StreamHandler\s*\("
)


def modules(directory):
    return {path.name for path in directory.iterdir() if path.is_file() and path.suffix == ".py"}


def _declared_names(init):
    """The names a package's `__init__.py` declares in `__all__`."""
    import ast

    tree = ast.parse(init.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            getattr(target, "id", None) == "__all__" for target in node.targets
        ):
            return [element.value for element in node.value.elts]
    return []


class Layout(unittest.TestCase):
    def test_every_module_sits_beside_the_command_or_in_one_capability(self):
        loose = modules(SRC) - BESIDE_THE_COMMAND - {"__init__.py"}

        self.assertEqual(loose, set(), f"modules outside every capability: {sorted(loose)}")

    def test_every_capability_is_a_package_that_declares_a_name(self):
        for name in sorted(CAPABILITIES):
            package = SRC / name
            declared = _declared_names(package / "__init__.py")

            self.assertTrue((package / "__init__.py").is_file(), f"{name} is not a package")
            self.assertTrue(declared, f"{name} declares no name")

    def test_no_package_is_one_the_capabilities_do_not_name(self):
        stray = {
            path.name
            for path in SRC.iterdir()
            if path.is_dir() and (path / "__init__.py").is_file()
        } - CAPABILITIES

        self.assertEqual(stray, set(), f"packages no capability names: {sorted(stray)}")

    def test_no_absolute_import_names_a_module_inside_a_package(self):
        names = "|".join(sorted(CAPABILITIES))
        pattern = re.compile(rf"from symphron\.(?:{names})\.[A-Za-z_]")
        offenders = []

        for directory in (SRC, ROOT / "tests"):
            for path in sorted(directory.rglob("*.py")):
                for number, line in enumerate(path.read_text().splitlines(), 1):
                    if pattern.search(line):
                        offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")

        message = "imports that name a module inside a package:\n" + "\n".join(offenders)

        self.assertEqual(offenders, [], message)

    def test_a_package_import_in_src_names_only_what_the_package_declares(self):
        import ast

        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or not node.module:
                    continue
                parts = node.module.split(".")
                if len(parts) != 2 or parts[0] != "symphron" or parts[1] not in CAPABILITIES:
                    continue
                declared = set(_declared_names(SRC / parts[1] / "__init__.py"))
                for alias in node.names:
                    if alias.name not in declared:
                        offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}: {alias.name}")

        message = "imports of names a package does not declare:\n" + "\n".join(offenders)

        self.assertEqual(offenders, [], message)

    def test_only_the_screen_package_writes_the_screen(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            if path.is_relative_to(SRC / "screen"):
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if SCREEN_WRITES.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")

        message = "modules that write the screen directly:\n" + "\n".join(offenders)

        self.assertEqual(offenders, [], message)

    def test_the_direct_write_pattern_names_the_writes_it_refuses(self):
        for line in (
            'print("x")',
            'print("x", file=sys.stderr)',
            'builtins.print("x")',
            'sys.stdout.write("x")',
            'sys.stderr.write("x")',
            'sys.stdout.buffer.write(b"x")',
            'sys.__stdout__.write("x")',
            "logging.basicConfig()",
            "logging.StreamHandler(sys.stderr)",
        ):
            with self.subTest(line=line):
                self.assertIsNotNone(SCREEN_WRITES.search(line))
        for line in ("_fingerprint(text)", 'out.write("x")', "logger.info('x')"):
            with self.subTest(line=line):
                self.assertIsNone(SCREEN_WRITES.search(line))
