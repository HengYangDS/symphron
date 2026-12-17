"""The shared case for the install command tests: an invented home with another tool's hook
entries in place, and helpers to write, read and digest its files."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

CLAUDE = ".claude/settings.json"
CODEX_HOOKS = ".codex/hooks.json"
CODEX_AGENTS = ".codex/AGENTS.md"
HERMES_SOUL = ".hermes/SOUL.md"
REPLY = "Speak in the person's own reply form.\n"


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        self.home.mkdir()
        self.write(
            CLAUDE,
            {
                "outputStyle": "kept",
                "hooks": {
                    "UserPromptSubmit": [
                        {"hooks": [{"type": "command", "command": "other-tool prompt"}]}
                    ],
                    "PreToolUse": [{"hooks": [{"type": "command", "command": "other-tool tool"}]}],
                },
            },
        )
        self.write(
            CODEX_HOOKS,
            {
                "hooks": {
                    "SessionStart": [
                        {"hooks": [{"type": "command", "command": "other-tool start"}]}
                    ]
                }
            },
        )

    def tearDown(self):
        self.folder.cleanup()

    def write(self, relative, value):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value, indent=2) + "\n"
        path.write_text(text, encoding="utf-8")
        return path

    def read(self, relative):
        return json.loads((self.home / relative).read_text(encoding="utf-8"))

    def digest(self, relative):
        return hashlib.sha256((self.home / relative).read_bytes()).hexdigest()

    def commands(self, relative, event):
        return [
            entry["command"]
            for group in self.read(relative)["hooks"].get(event, [])
            for entry in group.get("hooks", [])
        ]

    def reply(self, text=REPLY):
        path = Path(self.folder.name) / "reply.md"
        path.write_text(text, encoding="utf-8")
        return path

    def runs(self):
        root = self.state / "install"
        return sorted(path.name for path in root.iterdir()) if root.exists() else []
