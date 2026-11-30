"""Plan access form checks and byte-preserving compatibility with an approved older plan."""
import contextlib
from html import escape
import io
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from test_render_map import MapFixture

SKILL = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering"
with mock.patch.object(sys, "path", [str(SKILL / "scripts")] + sys.path):
    import render_pdf
    import migration_evidence
    import planstate
    from plan_access import check_access_form

TITLE = "Who can open what?"
FIXED = ("This page comes from reading the code. It does not prove that the project is protected. "
         "Only a test with separate fake users on a private copy can show whether these checks work.")
HEADINGS = ("Private data or action", "Way in", "Expected access and source", "Where checked",
            "What the check proves", "Result")
GUIDE_TEXT = ("A way in is how someone reaches data or starts an action. "
              "Check found means the code checks who is allowed to use that way in. "
              "No check found means we did not find the needed check, even if we found a login check. "
              "Could not confirm means we need more information to tell.")
GUIDE = '<p id="access-guide">' + GUIDE_TEXT + '</p>'
COVERAGE = '<p id="access-coverage">Routes and tables in api and db. Found 1, with 1 row. Unread: none.</p>'
NA = '<p id="access-na">Not applicable — local formatting only, as shown in format.py:1.</p>'
ROW = ["Saved draft (read)", "api/read.py:5", "Record owner (README.md:8)", "db/rules.sql:2",
       "Owns the record", "Check found"]


def table(*rows):
    head = "".join("<th>" + text + "</th>" for text in HEADINGS)
    body = "".join("<tr>" + "".join("<td>" + escape(text) + "</td>" for text in row) + "</tr>" for row in rows)
    return "<table><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table>"


def document(content, fixed=FIXED, coverage=COVERAGE, guide=GUIDE):
    return ('<!DOCTYPE html><html class="v2e-plan-3"><body><section id="access-review">'
            '<h2>' + TITLE + '</h2>' + coverage + guide + content + '<p>' + fixed + '</p></section></body></html>')


class ScriptPath:
    def setUp(self):
        super().setUp()
        script_path = mock.patch.object(sys, "path", [str(SKILL / "scripts")] + sys.path)
        script_path.start()
        self.addCleanup(script_path.stop)


class PlanAccess(ScriptPath, unittest.TestCase):
    def render(self, doc, names=None):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch).resolve()
            project = base / "project"
            project.mkdir()
            source, dest = project / "plan.html", project / "plan.pdf"
            source.write_bytes(doc.encode("utf-8"))
            command = ["render_pdf.py", str(source), str(dest)]
            if names:
                mapped = base / "names.json"
                mapped.write_bytes(names)
                command += ["--name-map", str(mapped)]
            out = io.StringIO()
            with contextlib.redirect_stderr(out), contextlib.redirect_stdout(out), \
                    mock.patch.object(render_pdf, "require_supported_platform"), \
                    mock.patch.object(render_pdf, "find_browser", return_value=None) as lookup:
                code = render_pdf.main(command)
            self.assertFalse(dest.exists())
            return code, out.getvalue(), lookup.call_count

    def refuses(self, doc, reason):
        code, output, lookups = self.render(doc)
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertEqual(lookups, 0)

    def test_removing_whole_section_from_current_template_still_refuses_print(self):
        template = (SKILL / "assets/plan-template.html").read_text(encoding="utf-8")
        without = re.sub(r'<section[^>]+id="access-review".*?</section>', '', template, flags=re.S)
        self.refuses(re.sub(r"\{\{[A-Z0-9_]+\}\}", "filled", without), "missing access section")

    def test_legacy_section_with_the_same_id_keeps_its_original_print_path(self):
        old = document("<p>Earlier project-specific notes.</p>").replace(' class="v2e-plan-3"', '')
        code, output, lookups = self.render(old)
        self.assertEqual((code, lookups), (3, 1), output)

    def test_previous_marked_plan_keeps_its_form_and_its_citation_rules(self):
        legacy_row = ROW[:]
        legacy_row[1] = "yes:1"  # Accepted in the old form, which may already be approved.
        old = document(table(legacy_row), guide="").replace("v2e-plan-3", "v2e-plan-2")
        self.assertEqual(self.render(old)[::2], (3, 1))
        self.refuses(old.replace('id="access-review"', 'id="other"'), "missing access section")

    def test_current_explanation_is_required_before_either_result_block(self):
        template = (SKILL / "assets/plan-template.html").read_text(encoding="utf-8")
        guide = (SKILL / "references/access-review.md").read_text(encoding="utf-8")
        self.assertIn(GUIDE, template)
        self.assertIn(GUIDE_TEXT, guide)
        self.assertIn("before the rows or “Not applicable” reason in both reports", guide)
        for body in (NA, table(ROW)):
            self.refuses(document(body, guide=""), "explanation")
            self.refuses(document(body, guide=GUIDE.replace("needed check", "login")), "explanation")
            self.refuses(document(body + GUIDE, guide=""), "in order")
        self.refuses(document(""), "either")
        self.refuses(document(table()), "body rows")

    def test_all_three_results_and_evidenced_exception_pass_separately(self):
        gap = [*ROW[:3], "api/session.py:7", "Signed in only", "No check found"]
        unknown = [*ROW[:3], "Hosted rule unavailable", "Unknown", "Could not confirm"]
        for body in (table(gap, ROW, unknown), NA):
            with self.subTest(body=body):
                code, output, lookups = self.render(document(body))
                self.assertEqual((code, lookups), (3, 1), output)
        self.refuses(document(table(ROW, gap)), "first")

    def test_refuses_missing_or_duplicate_branch_title_coverage_or_sentence(self):
        for body, reason in ((NA + table(ROW), "either"), ("", "either"), (table(), "body rows"),
                             (NA + NA, "either"), (NA.replace("local formatting only, as shown in format.py:1.", ""), "reason")):
            with self.subTest(body=body):
                self.refuses(document(body), reason)
        self.refuses(document(NA, fixed=""), "fixed")
        self.refuses(document(NA).replace(FIXED, "<!--" + FIXED + "-->"), "fixed")
        self.refuses(document(NA, coverage=""), "coverage")
        self.refuses(document(NA + '<div>one more unverified statement</div>'), "in order")
        self.refuses(document(table(ROW)).replace(COVERAGE, "").replace("</table>", "</table>" + COVERAGE),
                     "in order")
        self.refuses(document(NA).replace(TITLE, "Notes"), "title")
        self.refuses(document(table(ROW)).replace("Way in</th>", "Other</th>"), "headings")

    def test_requires_complete_cells_known_result_and_both_source_locations(self):
        for index in range(6):
            row = list(ROW)
            row[index] = " \t "
            with self.subTest(index=index):
                self.refuses(document(table(row)), "six nonempty")
        self.refuses(document(table(ROW[:-1])), "six nonempty")
        self.refuses(document(table([*ROW[:-1], "Passed"])), "unknown result")
        for index in (1, 3):
            for value in ("only a screen name", "file.py:0", "file.py:12x", ":12"):
                row = list(ROW)
                row[index] = value
                with self.subTest(index=index, value=value):
                    self.refuses(document(table(row)), "file:line")

    def test_accepts_file_locations_including_ranges_lists_and_markup(self):
        values = ("src/orders.ts:12", "src/orders.ts:12-20", "src/orders.ts:12–20",
                  "src/orders.ts:12, 40", "src/orders.ts:3-6, 9, 12–14",
                  "Read orders, src/orders.ts:12-20 (owner check).", "app/(auth)/orders/page.tsx:12",
                  "src/routes/$orderId.tsx:8", "src/[id]/page.tsx:9", "config/rules:4",
                  "See /tmp as background; then src/my folder/file.py:4",
                  "“src/orders.ts:9”", "&lt;config/rules:4&gt;", "src/a.py:4, according to the source.",
                  "Dockerfile:3", "Read (Dockerfile:3)", "Read → config/rules:4", "archive.7z:2",
                  "app/@private/{route}/x+y/~test/[draft.id]/name:13",
                  "dossier partagé/mes règles.sql:2", "المشروع/بيانات الحساب.sql:8",
                  "<code>src/orders.ts:12</code>", '<span class="path">src/orders.ts:12</span>')
        for value in values:
            with self.subTest(value=value):
                check_access_form(document(table(ROW)).replace(ROW[1], value))

    def test_refuses_false_locations_and_invalid_parts_of_lists(self):
        values = ("localhost:3000", "yes:1", "12:30", "https://example.org/src/orders.ts:40",
                  "file:///etc/file.py:9", "www.example.org:8080", "src/a.py:12, , 40",
                  "src/orders.ts:20-12", "src/orders.ts:20–12", "src/orders.ts:0",
                  "src/orders.ts:1, 0", "file.ts:3.2", "file.ts:12:00", "file.ts:3, -2", "src/orders.ts:12, 40-38", "src/orders.ts:4-",
                  "See ../outside/orders.ts:4", "/outside/orders.ts:4", "../outside/orders.ts:4", "127.0.0.1:3000")
        for value in values:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "file:line"):
                check_access_form(document(table(ROW)).replace(ROW[1], value))

    def test_long_citation_cells_finish_quickly(self):
        start = time.monotonic()
        for ending, valid in ((", config/rules:1", True), (", yes:1", False)):
            cell = ("ordinary long text " * 20000) + ("name:0, " * 10000) + ending
            source = document(table(ROW)).replace(ROW[1], cell)
            if valid:
                check_access_form(source)
            else:
                with self.assertRaisesRegex(ValueError, "file:line"):
                    check_access_form(source)
        path_only = "longdirectory/" * 10000 + "file.py"
        current = document(table(ROW)).replace(ROW[1], path_only)
        old = current.replace("v2e-plan-3", "v2e-plan-2").replace(GUIDE, "")
        for source in (old, current):
            with self.assertRaisesRegex(ValueError, "file:line"):
                check_access_form(source)
        self.assertLess(time.monotonic() - start, 4)

    def test_name_map_checks_citations_and_owner_prose_without_disclosing_names(self):
        names = b'{"HiddenFolder": "private-folder"}'
        for index in (0, 1, 2, 3, 4):
            row = list(ROW)
            row[index] = "HiddenFolder/" + row[index]
            current = document(table(row))
            self.assertEqual(self.render(current.replace("HiddenFolder", "private-folder"), names)[0], 3)
            code, output, lookups = self.render(current, names)
            self.assertEqual((code, lookups), (1, 0))
            self.assertNotIn("HiddenFolder", output)
        self.assertEqual(self.render(document(NA).replace("local formatting", "HiddenFolder"), names)[0], 1)

    def test_source_reading_instructions_preserve_scope_and_interpretation(self):
        guide = (SKILL / "references/access-review.md").read_text(encoding="utf-8")
        for phrase in ("pages and routes", "server endpoints", "tables and row rules", "higher rights",
                       "file storage", "realtime channels", "background jobs", "admin actions",
                       "read, create, change, delete, download or run", "shared records with private fields",
                       "where you looked", "how many have rows", "what was not read", ):
            self.assertIn(phrase, guide)
        for phrase in ("not stated: ask the owner", "user cannot change", "condition itself",
                       "hidden button", "route guard", "client-side role", "hard-to-guess ID", "only that someone is signed in",
                       "migration order", "replace, add to or drop", "permissive rules", "bypass row rules",
                       "reading and writing new values separately", "covering this way, this operation", "hosted dashboard", "planned login",
                       "No check found", "Check found", "Could not confirm", "Not applicable",
                       "immediately and separately", "outside C1–C16", "never count as Material", "NO MIGRATION REQUIRED",
                       "final message", "No check found** rows first", "requests to a running site or database",
                       "structural phase", "without attack steps", "public name-map labels", "not whether the reading is right", FIXED):
            self.assertIn(phrase, guide)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/access-review.md", skill)


@unittest.skipUnless(sys.platform == "darwin", "native approval and checkpoint publication require macOS")
class LegacyState(ScriptPath, MapFixture, unittest.TestCase):
    def test_reprint_resume_map_and_final_evidence_on_older_approved_plan(self):
        import render_map
        original = self.plan.read_bytes()
        self.assertNotIn(b"access-review", original)
        planstate.run(self.project, "append-ledger", "## date — DISPOSABLE FIXTURE CONFIRMED — confirmed\n".encode())
        # The same approval check guards resuming an older run and starting its baseline.
        planstate.run(self.project, "check-approval")
        printed = []

        def print_fixture(command, **kwargs):
            dest = next(arg.split("=", 1)[1] for arg in command if arg.startswith("--print-to-pdf="))
            Path(dest).write_bytes(b"%PDF-1.4\nfixture")
            printed.append(command)
            return subprocess.CompletedProcess(command, 0, b"", b"")

        with mock.patch.object(render_pdf, "find_browser", return_value="fixture"), \
                mock.patch.object(render_pdf, "subprocess", wraps=subprocess) as browser, \
                contextlib.redirect_stdout(io.StringIO()):
            browser.run.side_effect = print_fixture
            self.assertEqual(render_pdf.main(["render_pdf.py", str(self.plan), str(self.base / "legacy.pdf")]), 0)
            self.assertEqual(render_map.render_project(self.project), 0)
            for operation, label in (("create", "00-baseline"), ("create", "02-final"), ("verify", "02-final")):
                subprocess.run([sys.executable, "-IB", str(SKILL / "scripts/checkpoint.py"), "--project",
                                str(self.project), operation, label], capture_output=True, check=True)
            planstate.run(self.project, "append-ledger", ("## date — VIBE-TO-ENGINEERING — ALL GREEN — complete\n"
                          "Baseline checkpoint: 00-baseline\nFinal checkpoint: 02-final\n").encode())
            migration_evidence.generate(self.project)
        self.assertEqual(len(printed), 3)
        self.assertTrue(self.pdf.is_file())
        self.assertTrue((self.state / migration_evidence.PDF).is_file())
        self.assertEqual(self.plan.read_bytes(), original)
