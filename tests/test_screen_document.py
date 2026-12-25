"""The JSON document and the hook protocol object the presentation module writes."""

import io
import json
import unittest

from symphron.screen import (
    Field,
    Problem,
    Result,
    document,
    emit,
    emit_hook,
    emit_text,
    refuse_fault,
    refuse_usage,
)


class Document(unittest.TestCase):
    def test_a_successful_document_opens_with_the_header_and_keeps_key_order(self):
        out = io.StringIO()
        result = Result(
            command="symphron install",
            state="ok",
            keys=(("operation", "apply"), ("agents", [{"name": "codex"}]), ("note", "中文")),
        )
        code = emit(result, as_json=True, out=out)
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertTrue(text.endswith("\n"))
        self.assertIn('\n  "schema_version": 1,', text)
        self.assertIn("中文", text)
        self.assertNotIn("\\u4e2d", text)
        document = json.loads(text)
        self.assertEqual(
            list(document),
            ["schema_version", "ok", "state", "command", "operation", "agents", "note"],
        )
        self.assertEqual(document["schema_version"], 1)
        self.assertIs(document["ok"], True)
        self.assertEqual(document["state"], "ok")
        self.assertEqual(document["command"], "symphron install")
        self.assertEqual(document["agents"], [{"name": "codex"}])

    def test_a_waiting_document_carries_its_state_and_still_succeeds(self):
        result = Result(
            command="symphron install", state="waiting", next="symphron install --apply"
        )
        payload = document(result)
        self.assertEqual(list(payload), ["schema_version", "ok", "state", "command"])
        self.assertIs(payload["ok"], True)
        self.assertEqual(payload["state"], "waiting")

    def test_a_command_key_that_repeats_a_header_key_is_refused(self):
        for key in ("schema_version", "ok", "state", "command", "problem"):
            with self.subTest(key=key):
                result = Result(command="symphron install", keys=((key, "mine"),))
                with self.assertRaises(ValueError):
                    document(result)

    def test_a_refusal_is_a_document_with_a_problem(self):
        out = io.StringIO()
        result = Result(
            command="symphron install",
            state="refused",
            problem=Problem(
                title="invalid arguments",
                evidence="--bogus",
                impact="nothing changed",
                fix="usage: symphron install [--json]",
            ),
            exit_code=2,
        )
        code = emit(result, as_json=True, out=out)
        document = json.loads(out.getvalue())
        self.assertEqual(code, 2)
        self.assertIs(document["ok"], False)
        self.assertEqual(
            list(document),
            ["schema_version", "ok", "state", "command", "problem"],
        )
        self.assertEqual(document["state"], "refused")
        self.assertEqual(list(document["problem"]), ["title", "evidence", "impact", "fix"])
        self.assertEqual(document["problem"]["title"], "invalid arguments")
        self.assertEqual(document["problem"]["fix"], "usage: symphron install [--json]")

    def test_a_result_must_name_a_known_state_and_a_refusal_a_problem(self):
        with self.assertRaises(ValueError):
            Result(command="x", state="finished")
        with self.assertRaises(ValueError):
            Result(command="x", state="refused", exit_code=1)
        with self.assertRaises(ValueError):
            Result(command="x", state="ok", problem=Problem(title="t"), exit_code=0)
        with self.assertRaises(ValueError):
            Result(command="x", state="refused", problem=Problem(title="t"), exit_code=0)


class HookProtocol(unittest.TestCase):
    def test_the_hermes_object_is_indented_and_carries_no_symphron_header(self):
        out = io.StringIO()
        emit_hook({"context": "the projection"}, out)
        text = out.getvalue()
        self.assertTrue(text.startswith('{\n  "context": "the projection"\n}\n'))
        document = json.loads(text)
        self.assertEqual(list(document), ["context"])
        self.assertNotIn("schema_version", document)
        self.assertNotIn("ok", document)

    def test_the_claude_code_object_keeps_its_client_keys(self):
        out = io.StringIO()
        output = {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": "the projection",
            }
        }
        emit_hook(output, out)
        document = json.loads(out.getvalue())
        self.assertEqual(document, output)
        self.assertEqual(list(document), ["hookSpecificOutput"])

    def test_nothing_to_deliver_writes_nothing(self):
        out = io.StringIO()
        emit_hook({}, out)
        emit_hook(None, out)
        self.assertEqual(out.getvalue(), "")


class Fields(unittest.TestCase):
    def test_a_field_holds_a_label_a_value_and_optional_details(self):
        field = Field("label", "value", ("detail",))
        self.assertEqual((field.label, field.value, field.details), ("label", "value", ("detail",)))


class Refusals(unittest.TestCase):
    def test_a_usage_refusal_is_exit_two_with_the_arguments_and_the_usage(self):
        out = io.StringIO()
        code = refuse_usage(
            "symphron install", ["install", "--bogus"], "usage: symphron install", out=out
        )
        self.assertEqual(code, 2)
        self.assertEqual(
            out.getvalue().splitlines(),
            [
                "symphron install: refused",
                "invalid arguments",
                "evidence  install --bogus",
                "impact    nothing changed",
                "fix       usage: symphron install",
            ],
        )

    def test_a_usage_refusal_with_no_arguments_says_so(self):
        out = io.StringIO()
        refuse_usage("symphron", [], "usage: symphron", as_json=True, out=out)
        document = json.loads(out.getvalue())
        self.assertEqual(document["problem"]["evidence"], "(no arguments)")

    def test_a_fault_refusal_is_exit_one_with_the_fault_as_title(self):
        out = io.StringIO()
        code = refuse_fault(
            "symphron record status", ValueError("config is broken"), "nothing changed", out=out
        )
        self.assertEqual(code, 1)
        self.assertEqual(
            out.getvalue().splitlines()[:3],
            [
                "symphron record status: refused",
                "config is broken",
                "impact  nothing changed",
            ],
        )

    def test_a_fault_that_states_its_own_impact_keeps_it(self):
        class Partial(Exception):
            impact = "the ledger holds the new version"

        out = io.StringIO()
        refuse_fault(
            "symphron item add", Partial("the body cannot be replaced"), "nothing", out=out
        )
        self.assertIn("impact  the ledger holds the new version", out.getvalue())

    def test_emit_text_writes_the_text_as_given(self):
        out = io.StringIO()
        emit_text("symphron 1.2.3\n", out=out)
        self.assertEqual(out.getvalue(), "symphron 1.2.3\n")

    def test_a_stream_with_a_buffer_receives_utf8_bytes(self):
        class Buffered:
            def __init__(self):
                self.text = io.StringIO()
                self.buffer = io.BytesIO()

            def flush(self):
                self.text.flush()

            def write(self, value):
                return self.text.write(value)

        out = Buffered()
        emit_text("中文\n", out=out)
        self.assertEqual(out.buffer.getvalue(), "中文\n".encode())
        self.assertEqual(out.text.getvalue(), "")


class _Broken:
    def write(self, data):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        pass


class ClosedPipe(io.StringIO):
    def __init__(self):
        super().__init__()
        self.buffer = _Broken()

    def flush(self):
        pass


class BrokenOutput(unittest.TestCase):
    def test_text_to_a_closed_pipe_is_dropped_without_an_error(self):
        emit_text("x" * 10, out=ClosedPipe())

    def test_a_result_to_a_closed_pipe_keeps_its_exit_code(self):
        result = Result(command="symphron x", state="waiting")
        self.assertEqual(emit(result, out=ClosedPipe()), 0)

    def test_a_hook_output_to_a_closed_pipe_is_dropped_without_an_error(self):
        emit_hook({"hookSpecificOutput": {"additionalContext": "hello"}}, out=ClosedPipe())


if __name__ == "__main__":
    unittest.main()
