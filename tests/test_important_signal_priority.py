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

    def test_fix2_hand_labelled_forms_and_harmless_files(self):
        from important_fix2_examples import examples
        for path, area, code in examples():
            with self.subTest(path=path, area=area):
                result = from_source(path, code)
                if area is None:
                    self.assertIsNone(result)
                else:
                    self.assertIsNotNone(result)
                    self.assertIn(area, result[1]["area"].split("; "))

    def test_continuation_bound_physical_line_and_strength(self):
        ordinary = from_source("plain.ts", 'const output = axios(\n{url: location})')
        strong = from_source("plain.py", '\nreturn session.query(A).filter_by(active=True)\n@csrf_exempt')
        two = from_source("other.py", '@csrf_exempt\nreturn HttpResponseRedirect(chosen)')
        self.assertLess(two[0], strong[0])
        self.assertLess(strong[0], ordinary[0])
        self.assertEqual(ordinary[1]["reason"], "outgoing service request (line 1)")
        self.assertIn("isolation (line 3)", strong[1]["reason"])
        self.assertIn("transfers (line 2)", strong[1]["reason"])
        self.assertIsNone(from_source("part.ts", "Deno" + "\n" * 6 + ".serve(handler)"))

    def test_multiline_examples_do_not_hide_following_real_signals(self):
        fixtures = {
            "part.py": ('example = """CORS_ALLOW_ALL_ORIGINS\nCORS_ALLOW_ALL_ORIGINS = True\n"""\n'
                        'data = mark_safe(value)', "Outside text, links and commands"),
            "part.ts": ('const notes = `Call window.location = next\nwindow.location = target\n`\n'
                        'const { name: caption, permissions: grants } = account', "Identity and permissions"),
            "part.go": ('package library /* Routes\nr.POST(path, handle)\n*/\n'
                        'r.POST(path, write)', "Server entry points"),
        }
        for path, (source, expected) in fixtures.items():
            with self.subTest(path=path):
                _, row = from_source(path, source)
                self.assertEqual(row["area"], expected)
                self.assertIn("(line 4)", row["reason"])

    def test_unverified_tls_factory_references_are_inspection_leads(self):
        for path, source, line in [
            ("plain.py", "ssl._create_default_https_context = ssl._create_unverified_context", 1),
            ("adapter.py", "ctx_factory = (\n    tls._create_unverified_context\n)", 2),
            ("other.py", "factory = _create_unverified_context  # selected factory", 1),
        ]:
            with self.subTest(path=path):
                result = from_source(path, source)
                self.assertIsNotNone(result)
                self.assertEqual(result[1]["area"], "App and browser settings")
                self.assertIn("(line %d)" % line, result[1]["reason"])
        for source in ['# ssl._create_unverified_context', 'message = "ssl._create_unverified_context"',
                       'factory = ssl._create_unverified_context_copy']:
            self.assertIsNone(from_source('plain.py', source))

    def test_ordinary_storage_key_is_not_ranked_as_a_possible_key(self):
        for name, quote in [('SIDEBAR_KEY', '"'), ('DRAFTS_KEY', "'"), ('ERROR_KEY', '"')]:
            self.assertIsNone(from_source('panes.js', 'const %s = %swidgets%s;' % (name, quote, quote)))
