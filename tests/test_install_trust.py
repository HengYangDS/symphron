"""The check's trust states: Codex's trust and Hermes's consent, over invented homes."""

import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.install import apply, check

HERMES_CONFIG = """\
model:
  default: invented
hooks:
  pre_llm_call:
    - command: 'other-tool pre'
      timeout: 3
"""

ALLOWLIST = ".hermes/shell-hooks-allowlist.json"

# A fake `codex` executable that answers the app-server's `hooks/list` as a scenario says.
SCRIPT = """\
#!{python}
import json, os, subprocess, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
scenario = json.loads((here / "scenario.json").read_text(encoding="utf-8"))
seen = {{"argv": sys.argv[1:], "codex_home": os.environ.get("CODEX_HOME"), "cwd": os.getcwd(),
        "pid": os.getpid(), "requests": []}}


def save():
    (here / "seen.json").write_text(json.dumps(seen), encoding="utf-8")


def say(message):
    sys.stdout.write(json.dumps(message) + "\\n")
    sys.stdout.flush()


mode = scenario["mode"]
if mode == "exit":
    save()
    sys.exit(3)
if mode in ("silent", "stubborn"):
    body = "import signal, time; "
    if mode == "stubborn":
        body += "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    child = subprocess.Popen([sys.executable, "-c", body + "time.sleep(30)"])
    seen["child"] = child.pid
    save()
    time.sleep(60)
    sys.exit(0)
for line in sys.stdin:
    message = json.loads(line)
    seen["requests"].append(message)
    save()
    if "id" not in message:
        continue
    say({{"method": "invented/notification", "params": {{}}}})
    if message["method"] == "initialize":
        if mode == "true-id":
            say({{"id": True, "error": {{"code": -32600, "message": "not this request"}}}})
            say({{"id": 1.0, "error": {{"code": -32600, "message": "not this request"}}}})
            sys.stdout.write("\\n")
        say({{"id": message["id"], "result": {{"userAgent": "invented"}}}})
    elif mode == "refuse":
        say({{"id": message["id"], "error": {{"code": -32600, "message": "not supported"}}}})
    elif mode == "garbage":
        sys.stdout.write("not a message\\n")
        sys.stdout.flush()
    else:
        say({{"id": message["id"], "result": scenario["result"]}})
"""


def install_fake(folder: Path, mode: str = "answer", result: object = None) -> str:
    """Write the executable and its scenario into `folder`; return the executable's path."""
    folder.mkdir(parents=True, exist_ok=True)
    scenario = {"mode": mode, "result": result}
    (folder / "scenario.json").write_text(json.dumps(scenario), encoding="utf-8")
    path = folder / "codex"
    path.write_text(SCRIPT.format(python=sys.executable), encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def seen_by_fake(folder: Path) -> dict | None:
    """What the executable was started with and what it received, or None if it never started."""
    path = folder / "seen.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def listing(hooks: list) -> dict:
    """A `hooks/list` result holding `hooks` for one working directory."""
    return {"data": [{"cwd": "/invented", "hooks": hooks, "warnings": [], "errors": []}]}


def listed_hook(source: Path, event: str, status: str = "trusted", **fields) -> dict:
    """One listed hook, shaped as codex-cli 0.174.0 lists it."""
    value = {
        "key": f"{source}:{event}:0:0",
        "eventName": event,
        "handlerType": "command",
        "command": "symphron hook codex",
        "sourcePath": str(source),
        "source": "user",
        "enabled": True,
        "isManaged": False,
        "trustStatus": status,
        "currentHash": "sha256:invented",
        "displayOrder": 0,
        "timeoutSec": 15,
    }
    value.update(fields)
    return value


class Trust(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.state, self.bin = root / "home", root / "state", root / "bin"
        self.home.mkdir()
        self.write(".codex/hooks.json", json.dumps({"hooks": {}}))
        self.write(".hermes/config.yaml", HERMES_CONFIG)
        apply(self.home, self.state)
        self.config = (self.home / ".hermes/config.yaml").read_text(encoding="utf-8")
        self.source = Path(os.path.realpath(self.home / ".codex/hooks.json"))

    def tearDown(self):
        self.folder.cleanup()

    def write(self, relative, text):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def digests(self):
        return {
            str(path): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(self.home.rglob("*"))
            if path.is_file()
        }

    def agent(self, report, name):
        return next(agent for agent in report.agents if agent.name == name)

    def codex(self, mode="answer", hooks=None, result=None):
        if result is None and hooks is not None:
            result = listing(hooks)
        return install_fake(self.bin, mode, result)

    def symphron_hooks(self, prompt="trusted", start="trusted", stop="trusted"):
        return [
            listed_hook(self.source, "userPromptSubmit", prompt),
            listed_hook(self.source, "sessionStart", start, matcher="startup|resume|compact|fork"),
            listed_hook(self.source, "stop", stop),
            listed_hook(self.source, "interrupt"),
        ]

    def allow(self, *pairs):
        approvals = [{"event": event, "command": command} for event, command in pairs]
        self.write(ALLOWLIST, json.dumps({"approvals": approvals}))

    # Codex.

    def test_codex_reports_each_entry_with_its_own_trust_status(self):
        foreign = listed_hook(self.source, "stop", "untrusted", command="other-tool stop")
        executable = self.codex(hooks=[*self.symphron_hooks("modified", "untrusted"), foreign])
        before = self.digests()
        report = check(self.home, self.state, codex=executable)
        codex = self.agent(report, "codex")
        self.assertEqual(
            codex.trust,
            {
                "UserPromptSubmit": "modified",
                "SessionStart": "untrusted",
                "Stop": "trusted",
                "Interrupt": "trusted",
            },
        )
        self.assertIn("`/hooks`", codex.trust_fix)
        self.assertIn("in a folder that Codex already trusts", codex.trust_fix)
        self.assertEqual(self.digests(), before)

    def test_codex_is_asked_through_its_app_server_for_the_installed_home(self):
        executable = self.codex(hooks=self.symphron_hooks())
        check(self.home, self.state, codex=executable)
        seen = seen_by_fake(self.bin)
        self.assertEqual(seen["argv"], ["app-server"])
        self.assertEqual(seen["codex_home"], str(self.home / ".codex"))
        methods = [request["method"] for request in seen["requests"]]
        self.assertEqual(methods, ["initialize", "initialized", "hooks/list"])
        self.assertEqual(
            [os.path.realpath(cwd) for cwd in seen["requests"][2]["params"]["cwds"]],
            [os.path.realpath(seen["cwd"])],
        )
        self.assertFalse(os.path.exists(seen["cwd"]))

    def test_a_trusted_installation_names_no_step(self):
        report = check(self.home, self.state, codex=self.codex(hooks=self.symphron_hooks()))
        codex = self.agent(report, "codex")
        self.assertEqual(set(codex.trust.values()), {"trusted"})
        self.assertEqual(
            set(codex.to_dict()),
            {
                "block_file",
                "entries",
                "name",
                "other_entries",
                "output_style",
                "present",
                "reply_form",
                "reply_form_check",
                "skills",
                "trust",
            },
        )

    def test_an_entry_codex_does_not_list_or_lists_disabled(self):
        hooks = [
            listed_hook(self.source, "userPromptSubmit"),
            listed_hook(self.source, "sessionStart", enabled=False),
            listed_hook(self.home / "project/.codex/hooks.json", "stop"),
        ]
        report = check(self.home, self.state, codex=self.codex(hooks=hooks))
        self.assertEqual(
            self.agent(report, "codex").trust,
            {
                "UserPromptSubmit": "trusted",
                "SessionStart": "disabled/trusted",
                "Stop": "not listed",
                "Interrupt": "not listed",
            },
        )

    def test_two_listed_entries_for_one_event_show_both_states(self):
        hooks = [
            *self.symphron_hooks(),
            listed_hook(self.source, "stop", "modified"),
        ]
        report = check(self.home, self.state, codex=self.codex(hooks=hooks))
        self.assertEqual(self.agent(report, "codex").trust["Stop"], "modified/trusted")

    def test_codex_that_cannot_be_asked_is_reported_unread(self):
        cases = [
            (None, None, "unread: codex is not on PATH"),
            ("exit", None, "unread: codex exited before replying"),
            ("refuse", None, "unread: codex refused hooks/list (not supported)"),
            ("garbage", None, "unread: unexpected reply"),
            ("answer", {"data": "invented"}, "unread: unexpected reply"),
        ]
        for mode, result, expected in cases:
            with self.subTest(mode=mode, result=result):
                executable = mode and self.codex(mode, result=result)
                report = check(self.home, self.state, codex=executable)
                codex = self.agent(report, "codex")
                self.assertEqual(set(codex.trust.values()), {expected})
                self.assertEqual(set(codex.entries.values()), {"present"})
                self.assertIsNotNone(self.agent(report, "hermes").trust)

    def test_a_relative_source_path_makes_the_reply_unread(self):
        hooks = [*self.symphron_hooks(), listed_hook(Path(".codex/hooks.json"), "stop")]
        report = check(self.home, self.state, codex=self.codex(hooks=hooks))
        trust = self.agent(report, "codex").trust
        self.assertEqual(set(trust.values()), {"unread: unexpected reply"})

    def test_a_hook_of_unknown_shape_makes_the_reply_unread(self):
        hooks = [
            *self.symphron_hooks(),
            listed_hook(self.source, "stop", enabled="yes"),
        ]
        report = check(self.home, self.state, codex=self.codex(hooks=hooks))
        self.assertEqual(
            set(self.agent(report, "codex").trust.values()),
            {"unread: unexpected reply"},
        )

    def test_an_unknown_trust_status_is_unread_for_its_entry(self):
        report = check(
            self.home,
            self.state,
            codex=self.codex(hooks=self.symphron_hooks(stop="pending")),
        )
        trust = self.agent(report, "codex").trust
        self.assertEqual(trust["Stop"], "unread: unknown trust status 'pending'")
        self.assertEqual(trust["UserPromptSubmit"], "trusted")

    def test_an_unread_status_that_contains_a_waiting_word_needs_no_fix(self):
        report = check(
            self.home,
            self.state,
            codex=self.codex(hooks=self.symphron_hooks(stop="x/modified/y")),
        )
        codex = self.agent(report, "codex")
        self.assertEqual(
            set(codex.to_dict()),
            {
                "block_file",
                "entries",
                "name",
                "other_entries",
                "output_style",
                "present",
                "reply_form",
                "reply_form_check",
                "skills",
                "trust",
            },
        )

    def test_a_waiting_entry_beside_an_unread_one_still_names_the_fix(self):
        hooks = [
            *self.symphron_hooks()[:2],
            listed_hook(self.source, "stop", "modified"),
            listed_hook(self.source, "stop", "pending"),
        ]
        report = check(self.home, self.state, codex=self.codex(hooks=hooks))
        codex = self.agent(report, "codex")
        self.assertIn("`/hooks`", codex.trust_fix)
        self.assertEqual(codex.trust["Stop"], "modified/unread: unknown trust status 'pending'")

    def test_a_source_path_that_realpath_refuses_is_unread(self):
        for bad in ("/invented/\u0000/hooks.json", "/invented/\udfff/hooks.json"):
            with self.subTest(path=bad):
                hooks = [*self.symphron_hooks(), listed_hook(Path(bad), "stop")]
                report = check(self.home, self.state, codex=self.codex(hooks=hooks))
                trust = self.agent(report, "codex").trust
                self.assertEqual(set(trust.values()), {"unread: unexpected reply"})

    def test_a_silent_codex_is_stopped_at_the_deadline(self):
        executable = self.codex("silent")
        deadline = 5
        started = time.monotonic()
        with mock.patch("symphron.install.trust.DEADLINE", deadline):
            report = check(self.home, self.state, codex=executable)
        elapsed = time.monotonic() - started
        self.assertGreaterEqual(elapsed, deadline)
        self.assertLess(elapsed, deadline + 5)
        trust = self.agent(report, "codex").trust
        self.assertEqual(set(trust.values()), {f"unread: no reply within {deadline} s"})
        seen = seen_by_fake(self.bin)
        for pid in (seen["pid"], seen["child"]):
            self.assertTrue(self.ended(pid), pid)

    def ended(self, pid):
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.1)
        return False

    def test_a_child_that_ignores_sigterm_is_killed_within_the_deadline(self):
        executable = self.codex("stubborn")
        deadline = 5
        started = time.monotonic()
        with mock.patch("symphron.install.trust.DEADLINE", deadline):
            report = check(self.home, self.state, codex=executable)
        elapsed = time.monotonic() - started
        self.assertGreaterEqual(elapsed, deadline)
        self.assertLess(elapsed, deadline + 7)
        trust = self.agent(report, "codex").trust
        self.assertEqual(set(trust.values()), {f"unread: no reply within {deadline} s"})
        seen = seen_by_fake(self.bin)
        for pid in (seen["pid"], seen["child"]):
            self.assertTrue(self.ended(pid), pid)

    def test_only_a_reply_with_the_request_id_answers_it(self):
        executable = self.codex("true-id", hooks=self.symphron_hooks())
        report = check(self.home, self.state, codex=executable)
        self.assertEqual(set(self.agent(report, "codex").trust.values()), {"trusted"})

    def test_codex_is_not_started_without_symphrons_entries(self):
        self.write(".codex/hooks.json", json.dumps({"hooks": {}}))
        report = check(self.home, self.state, codex=self.codex(hooks=[]))
        self.assertEqual(
            set(self.agent(report, "codex").to_dict()),
            {
                "block_file",
                "entries",
                "name",
                "other_entries",
                "output_style",
                "present",
                "reply_form",
                "reply_form_check",
                "skills",
            },
        )
        self.assertIsNone(seen_by_fake(self.bin))

    # Hermes.

    def test_hermes_reports_each_entry_by_its_allowlist_pair(self):
        self.allow(
            ("pre_llm_call", "symphron hook hermes"),
            ("post_llm_call", "other-tool post"),
        )
        before = self.digests()
        report = check(self.home, self.state)
        hermes = self.agent(report, "hermes")
        self.assertEqual(
            hermes.trust,
            {
                "pre_llm_call": "approved",
                "post_llm_call": "not approved",
                "on_session_end": "not approved",
            },
        )
        self.assertIn("`hermes chat`", hermes.trust_fix)
        self.assertEqual(self.digests(), before)

    def test_a_missing_allowlist_approves_nothing(self):
        report = check(self.home, self.state)
        self.assertEqual(set(self.agent(report, "hermes").trust.values()), {"not approved"})

    def test_an_allowlist_with_a_byte_order_mark_is_read(self):
        approvals = [{"event": "pre_llm_call", "command": "symphron hook hermes"}]
        self.write(ALLOWLIST, b"\xef\xbb\xbf" + json.dumps({"approvals": approvals}).encode())
        report = check(self.home, self.state)
        self.assertEqual(self.agent(report, "hermes").trust["pre_llm_call"], "approved")

    def test_an_allowlist_that_cannot_be_trusted_is_unread(self):
        for name, text in {
            "not json": b"{",
            "not an object": b"[]",
            "approvals not a list": b'{"approvals": {}}',
            "not utf-8": b'{"approvals": ["\xff"]}',
        }.items():
            with self.subTest(name):
                self.write(ALLOWLIST, text)
                trust = self.agent(check(self.home, self.state), "hermes").trust
                self.assertEqual(
                    set(trust.values()),
                    {"unread: shell-hooks-allowlist.json cannot be read"},
                )

    def test_an_allowlist_past_the_depth_limit_is_unread(self):
        approvals = [{"event": "pre_llm_call", "command": "symphron hook hermes"}]
        deep = "[" * 1000 + "0" + "]" * 1000
        document = '{"approvals": ' + json.dumps(approvals) + ', "deep": ' + deep + "}"

        self.write(ALLOWLIST, document.encode())

        trust = self.agent(check(self.home, self.state), "hermes").trust
        self.assertEqual(set(trust.values()), {"unread: shell-hooks-allowlist.json cannot be read"})

    def auto_accept(self, lines):
        self.write(".hermes/config.yaml", f"{lines}\n{self.config}")
        return self.agent(check(self.home, self.state), "hermes").trust

    def test_hooks_auto_accept_is_read_as_hermes_reads_it(self):
        accepted = [
            "true",
            "True",
            "yes",
            "ON",
            "'yes'",
            '"1"',
            "' true '",
            "true # invented",
            "true\t# invented",
            "'yes' # invented",
            "&invented true",
        ]
        refused = ["false", "1", "'no'", "y", "null", ""]
        for value, expected in [(v, "auto-accept") for v in accepted] + [
            (v, "not approved") for v in refused
        ]:
            with self.subTest(value):
                trust = self.auto_accept(f"hooks_auto_accept: {value}".rstrip())
                self.assertEqual(set(trust.values()), {expected})

    def test_a_hooks_auto_accept_of_unknown_shape_is_unread(self):
        for lines in [
            "hooks_auto_accept:\n  - true",
            "hooks_auto_accept:\n- true",
            "hooks_auto_accept: [true]",
            "hooks_auto_accept: !!bool true",
            "hooks_auto_accept: true\nhooks_auto_accept: false",
            "hooks_auto_accept:true",
            "'hooks_auto_accept\": true",
            "hooks_auto_accept: a: b",
            "hooks_auto_accept: - true",
            "hooks_auto_accept: 'yes",
            "hooks_auto_accept: 'yes' trailing",
        ]:
            with self.subTest(lines):
                self.allow(("pre_llm_call", "symphron hook hermes"))
                trust = self.auto_accept(lines)
                self.assertEqual(trust["pre_llm_call"], "approved")
                self.assertTrue(trust["post_llm_call"].startswith("unread: "))
                self.assertIn("hooks_auto_accept", trust["post_llm_call"])

    def test_an_indented_comment_after_hooks_auto_accept_is_skipped(self):
        trust = self.auto_accept("hooks_auto_accept: true\n  # invented")
        self.assertEqual(set(trust.values()), {"auto-accept"})

    def test_a_configuration_with_a_byte_order_mark_is_refused(self):
        self.write(".hermes/config.yaml", "\ufeffhooks_auto_accept: true\n" + self.config)
        hermes = self.agent(check(self.home, self.state), "hermes")
        self.assertEqual(set(hermes.entries.values()), {"unreadable"})
        self.assertEqual(
            set(hermes.to_dict()),
            {
                "block_file",
                "entries",
                "hook_host",
                "name",
                "other_entries",
                "output_style",
                "present",
                "reply_form",
                "reply_form_check",
                "skills",
            },
        )

    def test_auto_accept_holds_even_when_the_allowlist_cannot_be_read(self):
        self.write(ALLOWLIST, b"{")
        trust = self.auto_accept("hooks_auto_accept: true")
        self.assertEqual(set(trust.values()), {"auto-accept"})

    # The command.

    def run_check(self, *flags):
        self.codex(hooks=self.symphron_hooks("modified"))
        environment = {
            "HOME": str(self.home),
            "SYMPHRON_HOME": str(self.state),
            "PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
        }
        out = io.StringIO()
        with mock.patch.dict(os.environ, environment), redirect_stdout(out):
            self.assertEqual(main(["install", "--check", *flags]), 0)
        return out.getvalue()

    def test_the_text_output_shows_each_state_and_each_step(self):
        text = self.run_check()
        self.assertIn("UserPromptSubmit present (modified)", text)
        self.assertIn("pre_llm_call present (not approved)", text)
        self.assertIn("start `codex`", text)
        self.assertIn("start `hermes chat`", text)

    def test_the_json_output_carries_the_trust_states(self):
        report = json.loads(self.run_check("--json"))
        codex = next(agent for agent in report["agents"] if agent["name"] == "codex")
        self.assertEqual(codex["trust"]["UserPromptSubmit"], "modified")
        claude = next(agent for agent in report["agents"] if agent["name"] == "claude-code")
        self.assertEqual(
            set(claude), {"entries", "name", "present", "reply_form", "reply_form_check"}
        )


if __name__ == "__main__":
    unittest.main()
