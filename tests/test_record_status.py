"""A record's state as `record status` reports it; on invented records only."""

import json

from local_zone import OFFSET, local_zone
from test_record_in_force import BODY, Case


class ReportingTheRecord(Case):
    def test_status_names_the_record_and_counts_its_items(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
        self.assertIn("1", out)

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
        self.write_config(scope=[self.inside])
        self.body.write_text(BODY + "\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("sha256:"), 2)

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
            {"state": "done", "updated_at": "2031-01-01T18:15:00Z"}, "2031-01-01T18:20:00Z"
        )
        self.assertIn(f"ledger update: 2031-01-02 00:00:00{OFFSET} done", out)
        self.assertIn(f"last delivery: 2031-01-02 00:05:00{OFFSET}, 120 characters", out)

    def test_a_failed_update_with_bytes_behind_states_its_time_in_local_time(self):
        failed = {"state": "failed", "failed_at": "2031-01-01T18:30:00Z", "behind": 10}
        out = self.status_in_zone(failed, "2031-01-01T18:20:00Z")
        self.assertIn(f"update: 2031-01-02 00:15:00{OFFSET} failed, 10 bytes still to be read", out)

    def test_a_stored_time_the_hook_did_not_stamp_is_shown_as_stored(self):
        out = self.status_in_zone({"state": "done", "updated_at": "yesterday"}, "2031-01-01 18:20")
        self.assertIn("ledger update: yesterday done", out)
        self.assertIn("last delivery: 2031-01-01 18:20, 120 characters", out)
