"""Kept print rules for tables in the measured plan."""
from pathlib import Path
import unittest


class PlanPrintFix1(unittest.TestCase):
    def test_table_rows_stay_together_and_headers_repeat(self):
        template = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/assets/plan-template.html"
        css = template.read_text(encoding="utf-8").split('<style>')[1].split('</style>')[0]
        self.assertIn('tr { break-inside: avoid; }', css)
        self.assertIn('thead { display: table-header-group; }', css)
