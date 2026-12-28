import json
import subprocess
import sys
import unittest
from pathlib import Path

import report


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())
        self.rows = self.data.get("_embedded", {}).get("records", [])

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            check=False,
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
        )

    def test_invalid_input_writes_no_report(self):
        self.data = {}
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_cursor_escaping_and_empty_page(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return {
                "_embedded": {
                    "records": [{"paging_token": "a&b"}] if len(calls) == 1 else []
                }
            }

        result = report.fetch_pages(3, fetch)
        self.assertEqual(len(report.records(result)), 1)
        self.assertEqual(calls, [report.URL, report.URL + "&cursor=a%26b"])

    def test_stalled_cursor(self):
        with self.assertRaisesRegex(ValueError, "stalled"):
            report.fetch_pages(
                3, lambda url: {"_embedded": {"records": [{"paging_token": "a"}]}}
            )

    def test_offline_pagination_rejected(self):
        self.assertEqual(self.cli("--pages", "2").returncode, 2)

    def test_diff(self):
        self.data = json.loads(Path("workflow.json").read_text())
        result = json.loads(self.cli("--baseline", "example.json").stdout)
        self.assertEqual(result["only_before"], ["USD:B"])
        self.assertEqual(result["only_after"], ["USD:C"])
        self.assertEqual(
            result["changed"]["USD:A"],
            {
                "enabled": ["auth_revocable"],
                "disabled": ["auth_required"],
                "authorized_delta": -1,
            },
        )

    def test_partial_flag_comparison(self):
        self.data = json.loads(Path("workflow.json").read_text())
        result = self.cli("--partial", "--baseline", "partial-baseline.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        comparison = json.loads(result.stdout)
        self.assertEqual(
            comparison,
            {
                "changed": {
                    "USD:A": {
                        "enabled": [],
                        "disabled": ["auth_required"],
                        "authorized_delta": -1,
                        "flags_missing_before": ["auth_revocable"],
                        "flags_missing_after": ["auth_immutable"],
                    }
                },
                "only_before": ["USD:B"],
                "only_after": ["USD:C"],
            },
        )

    def test_conflicting_snapshots(self):
        self.rows.append(dict(self.rows[0], flags={}))
        with self.assertRaises(ValueError):
            report.analyze(self.data)

    def test_boolean_flags(self):
        self.rows[0]["flags"]["auth_required"] = "false"
        with self.assertRaises(ValueError):
            report.analyze(self.data)
