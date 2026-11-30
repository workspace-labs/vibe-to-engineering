"""Completed plan form, public reading coverage and independently generated comparison data."""
from html import escape
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
from plan_important import added_paths, check_important_form, key_notice, populate, problems_table
from plan_manifest import check_for_print
from important_fixture import TEMPLATE


def record(path, lines, area="Sessions", reason="Session handling (line 1)"):
    return dict(path=path, lines=lines, area=area, reason=reason, lower=False)


RECORDS = [record("app/main.ts", 5), record("app/rules.sql", 8), record("jobs/weekly.py", 2)]
KEY = ("Possible key embedded", "Users could receive the value", "app/main.ts:1",
       "Seen in the code", "Replace it if it could be real", True)
OTHER = ("Old rule may still apply", "A decision could be inconsistent", "app/rules.sql:3",
         "Needs checking", "Compare the applied versions privately", False)


def completed(rows, citations, full, part, unread, template=None):
    doc = populate(template or TEMPLATE.read_text(encoding="utf-8"), rows)
    for i, cite in enumerate(citations, 1):
        doc = (doc.replace("{{IMPORTANT_LINES_%d}}" % i, escape(cite))
               .replace("{{IMPORTANT_RESULT_%d}}" % i, "Read the rule" if cite != "Not read" else "Time ran out"))
    for name, n in (("FULL", full), ("PART", part), ("UNREAD", unread)):
        doc = doc.replace("{{IMPORTANT_%s}}" % name, str(n))
    return re.sub(r"\{\{[A-Z0-9_]+\}\}", "Filled", doc)


class PlanImportant(unittest.TestCase):
    def setUp(self):
        self.page = completed(RECORDS, ["app/main.ts:4–5, 1-3, 2-4", "app/rules.sql:2, 4–6", "Not read"], 1, 1, 1)
        self.none = '<p id="outside-none">None found in the files we opened. Not read: 1.</p>'

    def test_partial_full_unread_and_added(self):
        check_important_form(self.page, RECORDS)
        extra = record("scripts/&notes.py", 2, area="Added", reason="Added by the agent")
        page = completed([extra], ["scripts/&notes.py:1–2"], 1, 0, 0)
        self.assertEqual(added_paths(page), ["scripts/&notes.py"])
        self.assertIn("Listed: 0. Opened in full: 1. Opened in part: 0. Not read: 0. Added: 1.", page)
        check_important_form(page, [extra])
        with self.assertRaisesRegex(ValueError, "Added"):
            check_important_form(page.replace(' class="added"', ""), [extra])

    def test_rejects_omissions_swaps_duplicates_citations_totals_empty_cells_and_changed_explanations(self):
        row = re.search(r'<tr><td>app/main.ts</td>.*?</tr>', self.page)[0]
        for before, after in [
                ('id="important-files"', 'id="gone"'), ('id="outside-structure"', 'id="gone"'),
                (row, ""), (row, row + row), ("<td>app/main.ts</td>", "<td>app/rules.sql</td>"),
                ("<td>Sessions</td>", "<td>Checks</td>"), ("Session handling (line 1)", "Changed reason"),
                ("app/main.ts:4–5, 1-3, 2-4", "app/main.ts:1-6"), ("app/rules.sql:2, 4–6", "src/other.py:1"),
                ("app/rules.sql:2, 4–6", "app/rules.sql:3, 0"), ("app/rules.sql:2, 4–6", "app/rules.sql:2-1"),
                ("app/rules.sql:2, 4–6", "Maybe opened"), ("Read the rule", " "), ("Time ran out", ""),
                ("Listed: 3.", ""), ("Opened in full: 1.", "Opened in full: 3."),
                ("Opened in part: 1.", ""), ("Not read: 1. Added", "Not read: 0. Added"),
                ("The program cannot prove", "The program proves"), ("outside the structure.", "protected."),
                (self.none, ""), (self.none, self.none + self.none), (self.none, self.none.replace("Not read: 1.", "")),
                (self.none, self.none.replace("1.", "0.")), (self.none, self.none + problems_table([OTHER]))]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                check_important_form(self.page.replace(before, after), RECORDS)

    def test_citations_and_measured_line_boundaries_including_unreadable(self):
        for cite, lines, accepted in (("Dockerfile:1", 1, True), ("./plain:4", 4, True),
                                      ("./plain:1-4", None, False), ("plain:1", 4, False),
                                      ("./plain:1–4 trailing", 4, False), ("plain:0", 0, False)):
            path = cite.split(":")[0].removeprefix("./")
            records = [record(path, lines)]
            page = completed(records, [cite], int(lines == 1), int(lines != 1), 0)
            with self.subTest(cite=cite):
                if accepted:
                    check_important_form(page, records)
                else:
                    with self.assertRaises(ValueError):
                        check_important_form(page, records)

    def test_key_first_both_certainties_and_first_page_notice(self):
        notice = key_notice([(KEY[2], "EXAMPLE_ID", "Yes")])
        cover = self.page.replace('<div id="key-notice"></div>', notice)
        table = problems_table([KEY, OTHER])
        page = cover.replace(self.none, table)
        check_important_form(page, RECORDS)
        for before, after in [(notice, ""), (notice, notice.replace("EXAMPLE_ID", "")),
                              (notice, notice.replace(KEY[2], OTHER[2])),
                              (notice, notice.replace("If it could be real", "If verified")),
                              (notice, notice.replace("Reaches users: Yes", "Maybe")), (table, problems_table([OTHER, KEY])),
                              ("Needs checking", "Confirmed"), (OTHER[2], "unknown:0"),
                              (OTHER[4], ""), (OTHER[1], ""), (table, problems_table([])),
                              (table, self.none), (table, table + self.none)]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                check_important_form(page.replace(before, after), RECORDS)
        misplaced = page.replace(notice, "").replace('<section class="sheet" id="phases">',
                                                    '<section class="sheet" id="phases">' + notice)
        with self.assertRaises(ValueError):
            check_important_form(misplaced, RECORDS)

    def test_long_list_and_escaped_names_work_without_dropping_rows(self):
        rows = [record("lib/" + "very-long-" * 17 + "&<%03d>.ts" % i, 2) for i in range(315)]
        page = completed(rows, ["Not read"] * len(rows), 0, 0, len(rows))
        self.assertIn("&amp;&lt;314&gt;", page)
        check_important_form(page, rows)
        with self.assertRaises(ValueError):
            check_important_form(page, rows[:-1])

    def test_standalone_print_checks_separate_snapshot_and_refuses_current_marker_removal(self):
        with tempfile.TemporaryDirectory() as temp:
            html = Path(temp).resolve() / "example.html"
            with self.assertRaisesRegex(ValueError, "generated"):
                check_for_print(html, self.page, True)
            report = html.with_name(html.name + ".important-files.json")
            report.write_text(json.dumps(dict(schema=1, rows=RECORDS)), encoding="utf-8")
            check_for_print(html, self.page, True)
            with self.assertRaisesRegex(ValueError, "marker"):
                check_for_print(html, self.page.replace("v2e-plan-4", ""), False)
            with self.assertRaises(ValueError):
                check_for_print(html, self.page.replace("app/main.ts", "lib/fake.ts"), True)
            report.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, "invalid"):
                check_for_print(html, self.page, True)


@unittest.skipUnless(sys.platform == "darwin", "state publication and source inventory require macOS")
class PlanImportantPublication(unittest.TestCase):
    def test_generation_publication_regeneration_and_saved_snapshot_reprint(self):
        import important_files
        import planstate
        import plan_trees
        from gitrun import Fail

        with tempfile.TemporaryDirectory() as base:
            project = Path(base).resolve() / "app"
            project.mkdir()
            (project / "auth.py").write_bytes(b"def sign_in():\n    return False\n")
            (project / "plain.txt").write_bytes(b"Just ordinary words.\n")
            rows = important_files.collect_project(project)
            self.assertEqual([row["path"] for row in rows], ["auth.py"])
            plan = plan_trees.build_plan(project, [])
            changed = plan_trees.build_plan(project, [{"op":"remove", "from":"auth.py"}])
            def block(text):
                return text.split('id="important-files"', 1)[1].split("</section>", 1)[0]
            self.assertEqual(block(plan), block(changed))
            def fill_generated(text):
                for key, val in (("LINES_1", "auth.py:1-2"), ("RESULT_1", "Inspected"), ("FULL", "1"),
                                 ("PART", "0"), ("UNREAD", "0")):
                    text = text.replace("{{IMPORTANT_" + key + "}}", val)
                return re.sub(r"\{\{[A-Z0-9_]+\}\}", "Filled", text)
            page = fill_generated(changed)
            planstate.run(project, "plan", page.encode())
            html = project / ".vibe-to-engineering" / planstate.PLAN
            manifest = html.with_name(html.name + ".important-files.json")
            original = manifest.read_bytes()
            self.assertEqual(json.loads(original)["rows"], rows)
            with self.assertRaises(ValueError):
                planstate.run(project, "plan", page.replace("Session", "Wrong").replace("auth.py", "missed.py").encode())
            self.assertEqual(html.read_bytes(), page.encode())
            self.assertEqual(manifest.read_bytes(), original)
            with self.assertRaisesRegex(Fail, "unmarked"):
                planstate.run(project, "plan", page.replace("v2e-plan-4", "").encode())
            (project / "auth.py").unlink()
            check_for_print(html, html.read_text(encoding="utf-8"), True)
