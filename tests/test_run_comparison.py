from copy import deepcopy
import unittest

from domino_upd.html_report import render_comparison_html
from domino_upd.run_comparison import compare_saved_runs


def saved_run(timestamp, entries):
    return {
        "id": timestamp,
        "created_at": timestamp,
        "delivery_path": "delivery",
        "requirements_text": '{"contract_version":"0.1"}',
        "report": {
            "status": "fail",
            "artifacts": [
                {"path": path, "status": status, "code": code}
                for path, status, code in entries
            ],
        },
    }


class RunComparisonTests(unittest.TestCase):
    def test_reports_resolved_remaining_and_new_issues(self):
        earlier = saved_run("2026-11-16T08:00:00+00:00", [
            ("fixed.txt", "fail", "missing"),
            ("still.txt", "fail", "missing"),
            ("new.txt", "pass", "match"),
            ("same.txt", "pass", "match"),
        ])
        later = saved_run("2026-11-16T09:00:00+00:00", [
            ("fixed.txt", "pass", "match"),
            ("still.txt", "review", "unreadable"),
            ("new.txt", "fail", "sha256_mismatch"),
            ("same.txt", "pass", "match"),
        ])
        result = compare_saved_runs(earlier, later)
        self.assertEqual(result["checked"], 4)
        self.assertEqual(
            [result[key][0]["path"] for key in ("resolved", "remaining", "new_issues")],
            ["fixed.txt", "still.txt", "new.txt"],
        )
        self.assertEqual(result["remaining"][0]["current_code"], "unreadable")

    def test_comparison_html_escapes_saved_values(self):
        path = "payload/<img src=x onerror=alert(1)>.txt"
        earlier = saved_run("2026-11-16T08:00:00+00:00", [(path, "fail", "missing")])
        later = saved_run("2026-11-16T09:00:00+00:00", [(path, "pass", "match")])

        document = render_comparison_html(compare_saved_runs(earlier, later))

        self.assertNotIn("<img", document)
        self.assertIn("payload/&lt;img src=x onerror=alert(1)&gt;.txt", document)
        self.assertIn("Resolved (1)", document)
        self.assertIn("Remaining (0)", document)
        self.assertIn("New issues (0)", document)

    def test_rejects_reversed_order_different_requirements_and_incomplete_evidence(self):
        earlier = saved_run("2026-11-16T08:00:00+00:00", [("fixed.txt", "fail", "missing")])
        later = saved_run("2026-11-16T09:00:00+00:00", [("fixed.txt", "pass", "match")])
        with self.assertRaisesRegex(ValueError, "earlier"):
            compare_saved_runs(later, earlier)
        changed = {**later, "requirements_text": "{}"}
        with self.assertRaisesRegex(ValueError, "same saved requirements"):
            compare_saved_runs(earlier, changed)
        incomplete = deepcopy(later)
        incomplete["report"]["artifacts"].clear()
        with self.assertRaisesRegex(ValueError, "different sets of saved checks"):
            compare_saved_runs(earlier, incomplete)
