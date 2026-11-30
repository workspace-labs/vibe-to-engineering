"""Hand-written expected coverage across project types, independent of the matching rules."""
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
import important_files
from plan_changes import PlanError
from private_names import NameMap
from treeview import display_path


class Saved:
    def __init__(self, entries, names=None):
        self.entries = entries
        self.paths = [key.encode() for key in entries]
        self.names = names
        self.verified = False

    def label(self, path):
        return display_path(path, self.names)

    def read_with_lines(self, path):
        entry = self.entries[path.decode()]
        return (None, "binary file", ()) if entry is None else (entry, None, ())

    def verify(self):
        self.verified = True


class ImportantFiles(unittest.TestCase):
    def test_hand_listed_files_for_four_projects(self):
        for entries, expected in [
            ({"views.ts": "let name = currentUser.name", "home.ts": "localStorage.setItem(k, v)",
              "style.css": "color: navy"}, ["views.ts", "home.ts"]),
            ({"source.go": "http.HandleFunc(route, serve)", "plan.sql": "CREATE POLICY view_items ON items",
              "types.go": "type Item struct {}"}, ["plan.sql", "source.go"]),
            ({"a.cjs": "new BrowserWindow(settings)", "b.swift": "openURL(link)",
              "c.js": "const brand = 'plain'"}, ["b.swift", "a.cjs"]),
            ({"main.py": "print(title.upper())", "labels.txt": "One local label per box."}, []),
        ]:
            source = Saved(entries)
            self.assertEqual([r["path"] for r in important_files.important_rows(source)], expected)
            self.assertTrue(source.verified)

    def test_each_area_can_be_found_in_an_ordinary_name(self):
        examples = [
            ("let k = process.env.SERVICE", "Keys and settings"),
            ("return auth.uid() == record.owner", "Identity and permissions"),
            ("alter table bucket add column updated timestamp", "Database and storage"),
            ("@app.route('/entries')", "Server entry points"),
            ("node.innerHTML = title", "Outside text, links and commands"),
            ("contextIsolation: true", "App and browser settings"),
            ("requests.post(base, data=data)", "Other services"),
            ("if balance < fee:", "Money, dates and limits"),
            ("except ValueError:\n    pass", "Saved data, errors and background work"),
        ]
        for code, expected in examples:
            row, = important_files.important_rows(Saved({"thing.src": "\r\n" + code + "\r"}))
            self.assertEqual(row["area"], expected)
            self.assertIn("(line 2)", row["reason"])
            self.assertEqual(row["lines"], 2 + code.count("\n"))

    def test_duplicate_rule_versions_grouped_signals_public_labels_and_priority(self):
        entries = {"rules/v2.py": "if amount > 12:\n    audit()", "rules/v1.py": "if amount > 10:\n    audit()",
                   "tests/rules.test.py": "def x():\n return Date.now()", "Missing": None,
                   "long/Form.ts": "// start\nrouter.post(path, handle)\nfetch(other)\nfetch(again)",
                   "login.py": "# local"}
        names = NameMap({"Form.ts": "private-widget"})
        rows = important_files.important_rows(Saved(entries, names))
        self.assertEqual([r["path"] for r in rows],
                         ["long/private-widget", "rules/v1.py", "rules/v2.py", "login.py",
                          "Missing", "tests/rules.test.py"])
        self.assertEqual(rows[0]["reason"], "incoming request handler (line 2); outgoing service request (line 3)")
        self.assertEqual(rows[-2]["lines"], None)
        self.assertTrue(rows[-1]["lower"])
        self.assertEqual(rows, important_files.important_rows(Saved(dict(reversed(list(entries.items()))), names)))

    def test_large_list_loses_no_generated_file_or_lower_priority_file(self):
        entries = {"examples/%04d.go" % n: "http.HandleFunc(path, action)" for n in range(360)}
        entries["server.go"] = "package main"
        entries["notes.md"] = "A normal sentence about a library."
        rows = important_files.important_rows(Saved(entries))
        self.assertEqual((len(rows), sum(r["lower"] for r in rows)), (361, 360))
        self.assertEqual(rows[0]["path"], "server.go")
        self.assertEqual([row["path"] for row in rows[1:]], sorted(k for k in entries if k.startswith("examples/")))

    def test_added_rows_need_a_unique_saved_public_name(self):
        source = Saved({"misc.txt": "one\rtwo", "route.ts": "router.get(route, read)"})
        rows = important_files.important_rows(source, ["misc.txt"])
        self.assertEqual(rows[-1], dict(area="Added", reason="Added by the agent", lines=2, path="misc.txt", lower=False))
        for selections in (["absent.md"], ["misc.txt", "misc.txt"], ["route.ts"]):
            with self.assertRaises(PlanError):
                important_files.important_rows(source, selections)


class InspectionInstructions(unittest.TestCase):
    def test_both_verdicts_include_reading_and_key_decisions(self):
        root = SCRIPTS.parent
        instructions = (root / "SKILL.md").read_text(encoding="utf-8")
        reading = (root / "references/source-reading.md").read_text(encoding="utf-8")
        report = (root / "references/important-files.md").read_text(encoding="utf-8")
        for name in ("source-reading.md", "important-files.md", "access-review.md"):
            self.assertIn(name, instructions.split("## 1. INSPECT (read-only)")[1].split("## 2.")[0])
        for words in ("every time you display saved project text", "cannot recognize every secret",
                      "cannot force an agent", "Never work around", "exposed", "History contents were not read"):
            self.assertIn(words, reading)
        for words in ("NO MIGRATION REQUIRED", "identical totals, rows", "both sections", "in their own words",
                      "replaced, or confirmed fake", "outside C1–C16", "Before backup, baseline checks, enrollment or Phase 1"):
            self.assertIn(words, report)
