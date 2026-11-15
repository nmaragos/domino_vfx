from html import escape
import unittest

from domino_upd.html_report import render_html


def report_01(status="pass"):
    return {
        "report_version": "0.1",
        "contract_version": "0.1",
        "contract_id": "synthetic-delivery",
        "status": status,
        "artifacts": [{
            "path": "payload/first.txt",
            "status": status,
            "code": "match",
            "expected_sha256": "a" * 64,
            "observed_sha256": "a" * 64,
        }],
    }


def report_02():
    report = report_01("fail")
    report.update(report_version="0.2", contract_version="0.2", artifacts=[], sequences=[{
        "pattern": "shots/shot.{frame:04d}.exr",
        "status": "fail",
        "dependencies": ["look/config.ocio"],
        "frames": [{
            "frame": 1001,
            "path": "shots/shot.1001.exr",
            "status": "fail",
            "code": "metadata_mismatch",
            "expected": {"width": 2, "color_space": "ACEScg"},
            "observed": {"width": 4, "color_space": "Linear"},
        }, {
            "frame": 1002,
            "path": "shots/shot.1002.exr",
            "status": "fail",
            "code": "missing",
            "expected": {"width": 2},
            "observed": None,
        }],
    }])
    return report


class HtmlReportTests(unittest.TestCase):
    def test_bagit_diagnostics_are_escaped_and_can_render_without_delivery_evidence(self):
        report = {
            "handoff_report_version": "0.1",
            "contract_id": "test",
            "status": "fail",
            "package": {
                "status": "fail",
                "code": "invalid_bag",
                "bagit_version": "1.0",
                "validator_version": "1.9.0",
                "payload_manifests": ["manifest-sha256.txt"],
                "payload_manifest_sha256": None,
                "diagnostic": "<script>package</script>",
            },
            "delivery": None,
        }
        html = render_html(report)
        self.assertIn("&lt;script&gt;package&lt;/script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("Delivery checks begin after the package passes.", html)
    def test_version_01_shows_status_and_integrity_evidence(self):
        for status in ("pass", "fail", "review"):
            with self.subTest(status=status):
                report = report_01(status)
                html = render_html(report)
                self.assertEqual(html, render_html(report))
                self.assertIn('<html lang="en">', html)
                self.assertEqual(html.count(f'class="{status}">{status.title()}</strong>'), 2)
                self.assertIn("payload/first.txt", html)
                self.assertIn("match", html)
                self.assertEqual(html.count("a" * 64), 2)
                self.assertNotIn("<h2>Sequences</h2>", html)

    def test_version_02_shows_sequence_and_frame_evidence_in_order(self):
        html = render_html(report_02())
        for expected in ("shots/shot.{frame:04d}.exr", "look/config.ocio",
                         "metadata_mismatch", "&quot;width&quot;: 2", "&quot;width&quot;: 4",
                         "ACEScg", "Linear", "missing", "Unavailable"):
            self.assertIn(expected, html)
        self.assertLess(html.index("shots/shot.1001.exr"), html.index("shots/shot.1002.exr"))

    def test_escapes_text_and_nested_metadata(self):
        report = report_02()
        marker = '<script>alert("injected") & 1</script>'
        report["contract_id"] = marker
        report["contract_version"] = marker
        sequence = report["sequences"][0]
        sequence["pattern"] = marker
        sequence["dependencies"] = [marker]
        sequence["frames"][0].update(path=marker, code=marker, expected={marker: [marker]})
        html = render_html(report)
        self.assertNotIn("<script>", html)
        self.assertEqual(html.count(escape(marker)), 6)
        self.assertEqual(html.count(escape(marker.replace('"', '\\"'))), 2)

    def test_rejects_malformed_or_unsupported_reports(self):
        invalid_status = report_01([])
        missing_digest = report_01()
        del missing_digest["artifacts"][0]["observed_sha256"]
        invalid_dependency = report_02()
        invalid_dependency["sequences"][0]["dependencies"] = [{}]
        invalid_frame = report_02()
        invalid_frame["sequences"][0]["frames"][0]["frame"] = True
        invalid_metadata = report_02()
        invalid_metadata["sequences"][0]["frames"][0]["observed"] = []
        for report, message in (
            ([], "report must be an object"),
            ({}, "report_version is required"),
            ({"report_version": "0.3"}, "unsupported report_version"),
            (invalid_status, "status has an invalid type"),
            (report_01("pending"), "status must be pass, fail, or review"),
            (missing_digest, "observed_sha256 is required"),
            (invalid_dependency, "dependencies must contain strings"),
            (invalid_frame, "frame has an invalid type"),
            (invalid_metadata, "observed has an invalid type"),
        ):
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    render_html(report)
