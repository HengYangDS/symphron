"""The shared case for the judge sidecar tests: an invented record, a session and a stub
sidecar written beside the test's files that stands in for the local judge."""

import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code

from symphron.delivery import handle
from symphron.record import entries

SESSION = claude_code.SESSION
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""

# A stub sidecar: it records the payload it was given beside itself and prints what its own
# `mode` file names, so a test controls the answer and can read the input back.
STUB = textwrap.dedent(
    """\
    #!{python}
    import json, sys, time
    from pathlib import Path
    here = Path(__file__).resolve().parent
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    (here / "last_input.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    with (here / "calls").open("a") as calls:
        calls.write("call\\n")
    mode = (here / "mode").read_text().strip() if (here / "mode").exists() else "proposal"
    if mode == "sleep":
        time.sleep(30)
    if mode == "child":
        import subprocess
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (here / "child.pid").write_text(str(child.pid))
        time.sleep(30)
    if mode == "not_ready":
        print(json.dumps({{"kind": "ambiguous", "target": None, "reading": None,
            "language": "unknown", "confidence": 0.0, "evidence_span": "",
            "abstain_reason": "model not loaded; loading it; no proposal"}}))
        sys.exit(0)
    if mode == "noise":
        print("not json")
        sys.exit(0)
    if mode == "fail":
        sys.exit(1)
    if mode == "no_reading":
        print(json.dumps({{"kind": "task", "target": None, "reading": None,
            "language": "en", "confidence": 0.9, "evidence_span": "",
            "abstain_reason": None}}))
        sys.exit(0)
    if mode == "confirm":
        print(json.dumps({{"kind": "confirm", "target": {{"entry": "D-1", "version": 1}},
            "reading": None, "language": "en", "confidence": 1.0,
            "evidence_span": "", "abstain_reason": None}}))
        sys.exit(0)
    print(json.dumps({{"kind": "constraint", "target": None,
        "reading": "The public API stays unchanged.", "language": "en", "confidence": 0.8,
        "evidence_span": "API unchanged", "abstain_reason": None}}))
    """
)


def user(text, uuid, *, origin=None, **extra):
    return claude_code.user(
        text, uuid, origin=origin or {"kind": "human"}, promptSource="typed", **extra
    )


class JudgeCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body, self.transcript = (
            root / "symphron",
            root / "record.md",
            root / "session.jsonl",
        )
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = self.home / "records" / "invented"
        self.bin = root / "judge"
        self.bin.mkdir()
        self.stub = self.bin / "judge.py"
        self.stub.write_text(STUB.format(python=sys.executable), encoding="utf-8")
        self.stub.chmod(0o755)
        self.configure(judge=True)
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, until="2099-12-31", sessions=(SESSION,), judge=True, extra=""):
        listed = ", ".join(f'"{s}"' for s in sessions)
        text = (
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'sessions = [{listed}]\nuntil = "{until}"\n'
        )
        if judge:
            text += (
                f'\n[judge]\ncommand = "{self.stub}"\nargs = ["--timeout", "8"]\n'
                "timeout_seconds = 2\n"
            )
        (self.home / "config.toml").write_text(text + extra, encoding="utf-8")

    def write_transcript(self, records):
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    def run_hook(self, event, **more):
        payload = {
            "hook_event_name": event,
            "session_id": SESSION,
            "transcript_path": str(self.transcript),
            "cwd": "/tmp",
        } | more
        return handle(payload, self.home, today="2031-01-02")

    def proposals(self):
        path = self.ledgers / "proposals.jsonl"
        self.assertTrue(path.exists(), "no proposals ledger was written")
        return [e for e in entries(path)]

    def mode(self, value):
        (self.bin / "mode").write_text(value, encoding="utf-8")

    def last_input(self):
        return json.loads((self.bin / "last_input.json").read_text(encoding="utf-8"))
