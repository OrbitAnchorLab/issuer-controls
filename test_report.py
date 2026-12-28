import json
import unittest
from pathlib import Path

from report import analyze


class ReportTest(unittest.TestCase):
    def test_example(self):
        data = json.loads(Path("example.json").read_text())
        self.assertEqual(
            analyze(data),
            {
                "USD:A": {"enabled": ["auth_required"], "authorized": 2},
                "USD:B": {"enabled": [], "authorized": 2},
            },
        )

    def test_missing_fields(self):
        with self.assertRaises(KeyError):
            analyze({})
