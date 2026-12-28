"""A record's state as `record status` reports it; on invented records only."""

import json

from local_zone import OFFSET, local_zone
from test_record_in_force import BODY, Case

from symphron.record import append, question_key, word_key


def field(out, label):
    """The value of one field of a `record status` frame, with its detail lines below it."""
    lines = out.splitlines()[1:]
    for index, line in enumerate(lines):
        if not line.startswith(label):
            continue
        rest = line[len(label) :]
        if not rest.startswith(" "):
            continue
        indent = len(rest) - len(rest.lstrip(" "))
        details = []
        for follow in lines[index + 1 :]:
            if follow.startswith(" " * indent) and follow.strip():
                details.append(follow.strip())
            else:
                break
        return "\n".join([rest.strip(), *details])
    return None


class ReportingTheRecord(Case):
    def test_the_hint_for_no_declared_record_names_the_end_date_flag(self):
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("no record is declared", out)
        self.assertIn("--until YYYY-MM-DD", out)

    def test_status_names_the_record_and_counts_its_items(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
        self.assertIn("1", out)

    def test_status_reports_destination_counts_over_own_typed_messages(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        base = {
            "kind": "words",
            "agent": "codex",
            "session": "s-1",
            "timestamp": "2031-01-01T00:00:00.000Z",
        }
        own = {**base, "source": "own", "text": "继续"}
        words = [
            {**own, "message_id": "m-1", "sha256": "h1"},
            {**own, "message_id": "m-2", "sha256": "h2", "text": "改成 CSV"},
            {
                **own,
                "source": "control",
                "control": "AskUserQuestion",
                "message_id": "m-3",
                "sha256": "h3",
            },
            {**own, "source": "relayed", "message_id": "m-4", "sha256": "h4"},
        ]
        append(ledgers / "words.jsonl", words, key=word_key)
        append(
            ledgers / "destinations.jsonl",
            [
                {
                    "kind": "destination",
                    "message_id": "m-1",
                    "sha256": "h1",
                    "to": {"item": "D-1"},
                    "by": {"agent": "claude-code", "session": "s-1"},
                    "at": "2031-01-01T00:00:00Z",
                }
            ],
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(field(out, "destinations"), "1 with one, 1 without, 0 by rule")

    def test_status_reports_unresolved_restatements(self):
        self.body.write_text(
            "### D-1 · decision · active\n\n- Words: 「Keep it.」\n"
            "- Reading: The public API stays as it is.\n\n"
            "### D-2 · decision · active\n\n- Words: 「Keep it too.」\n"
            "- Reading: The public API stays as it is.\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        text = "我这样理解：The public API stays as it is."
        append(
            ledgers / "questions.jsonl",
            [
                {
                    "kind": "restatement",
                    "agent": "claude-code",
                    "session": "s-1",
                    "message_id": "rec-a1",
                    "timestamp": "2026-12-19T09:00:00.000Z",
                    "position": 0,
                    "text": text,
                    "sha256": __import__("hashlib").sha256(text.encode()).hexdigest(),
                }
            ],
            key=question_key,
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(
            field(out, "unresolved restatements").splitlines(),
            ["1", f"rec-a1 fits D-1, D-2: {text}"],
        )

    def test_status_says_when_there_are_no_unresolved_restatements(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(field(out, "unresolved restatements"), "none")

    def test_status_reports_a_damaged_question_log_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        (ledgers / "questions.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertTrue(field(out, "unresolved restatements").startswith("cannot be read"))

    def test_status_reports_a_damaged_destinations_ledger_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        ledgers.mkdir(parents=True, exist_ok=True)
        (ledgers / "destinations.jsonl").write_text('{"kind": "destination"}\n', encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertTrue(field(out, "destinations").startswith("cannot be read"))

    def test_status_reports_a_damaged_words_ledger_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        ledgers.mkdir(parents=True, exist_ok=True)
        (ledgers / "words.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertTrue(field(out, "destinations").startswith("cannot be read"))

    def test_status_reports_a_destination_fault_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        own = {
            "kind": "words",
            "agent": "codex",
            "session": "s-1",
            "timestamp": "2031-01-01T00:00:00.000Z",
            "source": "own",
            "message_id": "m-1",
            "text": "继续",
        }
        append(ledgers / "words.jsonl", [own], key=word_key)
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertTrue(field(out, "destinations").startswith("cannot be read"))

    def test_status_reports_a_malformed_withdrawals_ledger_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        append(
            ledgers / "withdrawals.jsonl",
            [
                {
                    "kind": "withdrawal",
                    "ledger": "words",
                    "message_id": "m-1",
                    "at": "2031-01-01T00:00:00Z",
                    "by": {"agent": "a"},
                }
            ],
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertTrue(field(out, "destinations").startswith("cannot be read"))

    def test_status_names_an_expired_record(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("expired", out.lower())

    def test_a_body_deleted_after_the_declaration_is_reported_not_crashed(self):
        self.write_config(scope=[self.inside])
        self.body.unlink()
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
        self.assertIn("cannot be read", out)

    def test_a_body_changed_after_the_declaration_shows_both_hashes(self):
        import hashlib

        self.write_config(scope=[self.inside])
        declared = self.body.read_bytes()
        self.body.write_text(BODY + "\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("sha256:" + hashlib.sha256(declared).hexdigest(), out)
        self.assertIn("sha256:" + hashlib.sha256(self.body.read_bytes()).hexdigest(), out)
        self.assertIn("changed outside the product", out)

    def test_status_reads_items_from_the_ledger_and_names_the_first_hand_edit(self):
        self.write_config(scope=[self.inside])
        lines = self.body.read_text(encoding="utf-8").splitlines()
        lines[4] = "- Words: 「Something else.」"
        self.body.write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(field(out, "items"), "1 (1 active)")
        self.assertTrue(field(out, "body changed outside the product").startswith("line 5:"))
        self.assertIn("changed outside the product", out)

    def test_status_reports_a_record_without_an_items_ledger(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        for suffix in ("", ".head"):
            (ledgers / f"items.jsonl{suffix}").unlink()
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("symphron record import --record invented", out)
        self.assertIsNone(field(out, "items"))
        self.assertIsNone(field(out, "body defects"))

    def test_status_reports_a_damaged_items_ledger_not_crashes(self):
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        (ledgers / "items.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("items ledger cannot be read", out)

    def status_in_zone(self, status, delivered_at):
        """`record status` in a fixed zone, over one status file and one logged delivery."""
        self.write_config(scope=[self.inside])
        ledgers = self.home / "records" / "invented"
        (ledgers / "status").mkdir(parents=True)
        (ledgers / "status" / "s.json").write_text(json.dumps(status), encoding="utf-8")
        delivery = {"at": delivered_at, "chars": 120, "agent": "claude-code"}
        (ledgers / "deliveries.jsonl").write_text(json.dumps(delivery) + "\n", encoding="utf-8")
        with local_zone():
            code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        return out

    def test_status_states_its_times_in_the_hosts_local_time(self):
        out = self.status_in_zone(
            {"state": "done", "updated_at": "2031-01-01T18:15:00Z"},
            "2031-01-01T18:20:00Z",
        )
        self.assertEqual(
            field(out, "ledger update"),
            f"2031-01-02 00:00:00{OFFSET} done; "
            f"last delivery: 2031-01-02 00:05:00{OFFSET}, 120 characters",
        )

    def test_a_failed_update_with_bytes_behind_states_its_time_in_local_time(self):
        failed = {"state": "failed", "failed_at": "2031-01-01T18:30:00Z", "behind": 10}
        out = self.status_in_zone(failed, "2031-01-01T18:20:00Z")
        self.assertTrue(
            field(out, "ledger update").startswith(
                f"2031-01-02 00:15:00{OFFSET} failed, 10 bytes still to be read"
            )
        )

    def test_a_running_update_with_rows_behind_names_how_many(self):
        running = {"state": "running", "started_at": "2031-01-01T18:30:00Z", "behind_rows": 3}
        out = self.status_in_zone(running, "2031-01-01T18:20:00Z")
        self.assertIn("3 rows still to be read", field(out, "ledger update"))

    def test_a_stored_time_the_hook_did_not_stamp_is_shown_as_stored(self):
        out = self.status_in_zone({"state": "done", "updated_at": "yesterday"}, "2031-01-01 18:20")
        self.assertEqual(
            field(out, "ledger update"),
            "yesterday done; last delivery: 2031-01-01 18:20, 120 characters",
        )


class BodyDefects(Case):
    """An item in force that cannot be acted on, as `record status` reports it."""

    def status(self):
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        return out

    def test_an_item_in_force_that_lacks_a_required_field_is_listed(self):
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n\n"
            "### C-1 · constraint · active\n\n- Words: 「No new dependencies.」\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "3")
        self.assertIn("T-1 (task) lacks Carrier", out)
        self.assertIn("T-1 (task) lacks Plan", out)
        self.assertIn("C-1 (constraint) lacks Held by", out)

    def test_a_plan_that_does_not_name_the_item_is_listed(self):
        (self.root / "notes").mkdir()
        (self.root / "notes" / "plan.md").write_text("Steps for T-10.\n", encoding="utf-8")
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: notes/plan.md\n"
            "- Plan: notes/plan.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) Plan notes/plan.md does not name it", out)

    def test_a_plan_that_names_the_item_is_not_a_defect(self):
        (self.root / "notes").mkdir()
        (self.root / "notes" / "plan.md").write_text("T-1: ship it.\n", encoding="utf-8")
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: notes/plan.md\n"
            "- Plan: notes/plan.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        self.assertEqual(field(self.status(), "body defects").splitlines()[0], "none")

    def test_none_with_a_reason_counts_as_present(self):
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: the suite\n"
            "- Plan: none — the suite is the plan\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        self.assertEqual(field(self.status(), "body defects").splitlines()[0], "none")

    def test_an_item_not_in_force_is_not_checked(self):
        self.body.write_text("### T-1 · task · done\n\n- Words: 「Shipped.」\n", encoding="utf-8")
        self.write_config(scope=[self.inside])
        self.assertEqual(field(self.status(), "body defects").splitlines()[0], "none")

    def test_a_plan_in_the_repository_root_is_found_from_a_body_below_it(self):
        (self.root / ".git").mkdir()
        (self.root / "plan.md").write_text("T-1: ship it.\n", encoding="utf-8")
        (self.root / "notes").mkdir()
        self.body = self.root / "notes" / "body.md"
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n"
            "- Carrier: plan.md\n- Plan: plan.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        self.assertEqual(field(self.status(), "body defects").splitlines()[0], "none")

    def test_a_plan_file_that_is_missing_is_listed(self):
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: notes/gone.md\n"
            "- Plan: notes/gone.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) Plan notes/gone.md does not name it", out)

    def test_a_plan_file_that_cannot_be_decoded_is_listed_not_crashed(self):
        (self.root / "notes").mkdir()
        (self.root / "notes" / "plan.md").write_bytes(b"T-1 \xff\xfe")
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: notes/plan.md\n"
            "- Plan: notes/plan.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) Plan notes/plan.md does not name it", out)

    def test_an_empty_field_is_missing(self):
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: \n"
            "- Plan: none — none yet\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) lacks Carrier", out)

    def test_a_plan_that_names_no_file_is_listed(self):
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: the suite\n"
            "- Plan: the suite is the plan\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) Plan the suite is the plan names no .md file", out)

    def test_a_plan_naming_an_identifier_that_only_starts_alike_is_listed(self):
        (self.root / "notes").mkdir()
        (self.root / "notes" / "plan.md").write_text(
            "T-1A, T-1_old and X-T-1 ship it.\n", encoding="utf-8"
        )
        self.body.write_text(
            "### T-1 · task · active\n\n- Words: 「Ship it.」\n- Carrier: notes/plan.md\n"
            "- Plan: notes/plan.md\n",
            encoding="utf-8",
        )
        self.write_config(scope=[self.inside])
        out = self.status()
        self.assertEqual(field(out, "body defects").splitlines()[0], "1")
        self.assertIn("T-1 (task) Plan notes/plan.md does not name it", out)
