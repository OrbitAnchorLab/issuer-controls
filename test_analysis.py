import json
import subprocess
import sys
import unittest
from pathlib import Path

import stellar_issuer_controls as app


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_issuer_isolation(self):
        result = json.loads(self.cli("--by-issuer").stdout)
        self.assertEqual(set(result), {"A", "B"})
        self.assertEqual(result["A"]["enabled_by_code"]["USD"], ["auth_required"])

    def test_multiple_codes(self):
        rows = self.data["_embedded"]["records"]
        rows.extend([rows[0].copy(), dict(rows[0], asset_code="EUR")])
        group = app.by_issuer(app.analyze(self.data))["A"]
        self.assertEqual(group["codes"], ["EUR", "USD"])
        self.assertEqual(group["authorized"], 4)

    def test_empty(self):
        self.assertEqual(app.by_issuer({}), {})

    def test_conflicting_options(self):
        self.assertEqual(
            self.cli("--by-issuer", "--baseline", "example.json").returncode, 2
        )
