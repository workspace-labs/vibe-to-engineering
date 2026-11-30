"""F08. Real masking feeds a separately hand-labelled signal bank and ordering checks."""
import json
from pathlib import Path
import sys
import unittest

from important_signal_examples import GROUPS, HARMLESS, cases

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
from important_files import classify
from source_mask import mask_source_with_lines


def from_source(path, code):
    text, locations = mask_source_with_lines(code, path)
    return classify(path.encode(), path, text, None, locations)


class SignalPriority(unittest.TestCase):
    def test_hand_labelled_language_forms(self):
        for expected, examples in GROUPS.items():
            for path, code in cases(examples):
                with self.subTest(expected=expected, path=path):
                    result = from_source(path, "\n" + code + "\n")
                    self.assertIsNotNone(result)
                    row = result[1]
                    self.assertIn(expected, row["area"].split("; "))
                    self.assertIn("(line 2)", row["reason"])

    def test_harmless_files_and_name_only_sql_lead(self):
        for path, code in cases(HARMLESS):
            with self.subTest(path=path):
                result = from_source(path, code)
                if path.endswith(".sql"):
                    self.assertEqual(result[1]["reason"], "stored records, rules or file transfers (file name)")
                else:
                    self.assertIsNone(result)

    def test_second_independently_labelled_bank(self):
        bank = Path(__file__).with_name("fixtures") / "important-signals.json"
        cases = json.loads(bank.read_text(encoding="utf-8"))
        for name, case in cases.items():
            with self.subTest(name=name):
                code = case["source"].replace("FAKE_VALUE", "synthetic" + "word")
                result = from_source(name, code)
                if case["area"]:
                    self.assertIsNotNone(result)
                    self.assertIn(case["area"], result[1]["area"].split("; "))
                else:
                    self.assertIsNone(result)

    def test_strong_reasons_precede_settings_and_names(self):
        fixtures = {
            "gamma.js": "const id = process.env.SERVICE",
            "alpha.py": "@login_required\nrows = connection.execute('DELETE FROM editions')",
            "settings.rb": "# no executable code",
            "beta.go": "mux.HandleFunc(path, list)",
            "examples/sample.py": "@login_required\nrows = connection.execute('DELETE FROM editions')",
            "delta.py": "heading = 'a'\napi_token = '" + "".join(["dew", "berry", "bird"]) + "'",
        }
        def ranked(order):
            return [row for _,row in sorted(from_source(path, fixtures[path]) for path in order)]
        result = ranked(fixtures)
        self.assertEqual([r["path"] for r in result], ["alpha.py", "delta.py", "beta.go", "gamma.js", "settings.rb", "examples/sample.py"])
        self.assertIn("possible key (line 2)", result[1]["reason"])
        self.assertNotIn("dew" + "berry", str(result))
        self.assertEqual(result, ranked(reversed(fixtures)))
        self.assertIsNone(from_source("ordinary.ts", 'const message = "<hidden value>"'))
