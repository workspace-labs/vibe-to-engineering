"""Older approved plans remain usable. Review-era plans require regeneration."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from test_render_map import APPROVAL, MapFixture, SCOPE_SENTENCE

SKILL = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering"
with mock.patch.object(sys, "path", [str(SKILL / "scripts")] + sys.path):
    import render_pdf
    import migration_evidence
    import planstate


class ScriptPath:
    def setUp(self):
        super().setUp()
        script_path = mock.patch.object(sys, "path", [str(SKILL / "scripts")] + sys.path)
        script_path.start()
        self.addCleanup(script_path.stop)


@unittest.skipUnless(sys.platform == "darwin", "native approval and checkpoint publication require macOS")
class LegacyState(ScriptPath, MapFixture, unittest.TestCase):
    def exercise_current_plan(self, replacement, *, valid, refusal=None):
        self.write_plan(current_form=True)
        document = self.plan.read_text(encoding="utf-8")
        self.assertEqual(document.count(SCOPE_SENTENCE), 1)
        document = document.replace(SCOPE_SENTENCE, replacement)
        self.plan.write_text(document, encoding="utf-8")
        self.fingerprint_plan()
        self.write_mapping()
        output = self.base / "printed.pdf"
        name_map = self.base / "names.json"
        name_map.write_text('{"Synthetic private name": "private-name"}', encoding="utf-8")
        # Only the browser is a stand-in. Exercise the actual CLI and publication boundaries.
        browser = self.base / "fixture-browser"
        browser.write_text('#!/bin/sh\nfor arg do\n  case "$arg" in --print-to-pdf=*) '
                           'printf "%s" "%PDF-1.4 fixture" > "${arg#--print-to-pdf=}";; esac\ndone\n')
        browser.chmod(0o700)
        env = dict(os.environ, V2E_BROWSER=str(browser), HOME=str(self.home))
        project = ["--project", str(self.project)]
        approve = "## date — PLAN APPROVED v1 — confirmed\n".encode()
        operations = [
            ("publish", "planstate.py", project + ["plan"], document.encode(), True),
            ("print", "render_pdf.py", [str(self.plan), str(output)], b"", True),
            ("record approval", "planstate.py", project + ["append-ledger"], approve, False),
            ("check approval", "planstate.py", project + ["check-approval"], b"", False),
            ("map", "render_map.py", project, b"", True),
        ]
        for operation, script, args, payload, accepts_names in operations:
            for confidential in ([False, True] if accepts_names else [False]):
                with self.subTest(operation=operation, confidential=confidential):
                    self.write_ledger(APPROVAL, "DISPOSABLE FIXTURE CONFIRMED")
                    if valid and operation == "record approval":
                        self.ledger.write_bytes(self.ledger.read_bytes().split(b"## 2026")[0])
                    previous_ledger = self.ledger.read_bytes()
                    command = [sys.executable, "-IB", str(SKILL / "scripts" / script)] + args
                    if operation == "record approval" and valid:
                        command += ["--presentation", "1" * 32]
                    if confidential:
                        command += ["--name-map", str(name_map)]
                    done = subprocess.run(command, input=payload, capture_output=True, env=env, timeout=30)
                    if valid:
                        self.assertEqual(done.returncode, 0, done.stderr)
                    else:
                        self.assertEqual(done.returncode, 1, done.stderr)
                        self.assertIn(refusal or (b"This plan is missing the required scope sentence. "
                                                  b"Restore the sentence from the current plan template."), done.stderr)
                        self.assertNotIn(b"Traceback", done.stderr)
                        self.assertEqual(self.ledger.read_bytes(), previous_ledger)
                        for path in (output, self.html, self.pdf, self.approved_copy()):
                            self.assertFalse(path.exists(), path)
        if valid:
            for path in (output, self.html, self.pdf, self.approved_copy()):
                self.assertTrue(path.is_file(), path)

    def test_current_plan_with_scope_sentence_passes_each_command(self):
        self.exercise_current_plan(SCOPE_SENTENCE, valid=True)

    def test_current_plan_with_removed_scope_sentence_is_refused_by_each_command(self):
        self.exercise_current_plan("", valid=False)

    def test_current_plan_with_reworded_scope_sentence_is_refused_by_each_command(self):
        self.exercise_current_plan("This plan reviewed your code and found it safe.", valid=False)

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
        report = (self.state / migration_evidence.HTML).read_text()
        result = report.split("<h2>Recorded outcome</h2>", 1)[1].split("<h2>Folder measurements</h2>", 1)[0]
        for words in ("Approved scope", "approved plan v1", "Phase 1 — Move flow", "Phase 2 — Move records", "ALL GREEN"):
            self.assertIn(words, result)
        self.assertEqual(self.plan.read_bytes(), original)

    def test_current_scope_must_be_inside_the_template_cover(self):
        self.exercise_current_plan('</section><section class="sheet" id="different"><p>' +
                                   SCOPE_SENTENCE + '</p>', valid=False)

        # A second element claiming to be the cover cannot supply the missing sentence.
        self.exercise_current_plan('</section><section class="sheet" id="summary"><p>' +
                                   SCOPE_SENTENCE + '</p>', valid=False,
                                   refusal=b"This plan has more than one summary cover.")

    def test_new_unmarked_plan_cannot_be_published_printed_or_newly_approved(self):
        # Remove both identifiers, as in the original finding. A historical approval
        # for different bytes must not make this new draft eligible for a reprint.
        self.write_plan(current_form=True)
        unmarked = self.plan.read_text().replace(' class="v2e-plan-5"', '').replace(SCOPE_SENTENCE, '')
        self.plan.write_text(unmarked)
        printable = self.base / "standalone.html"
        printable.write_text(unmarked)
        output = self.base / "unmarked.pdf"
        args = ["--project", str(self.project)]
        operations = [("planstate.py", args + ["plan"], unmarked.encode()),
                      ("planstate.py", args + ["append-ledger"], "## date — PLAN APPROVED v1 — confirmed\n".encode()),
                      ("render_pdf.py", [str(printable), str(output)], b""),
                      ("render_pdf.py", [str(self.plan), str(output)], b"")]
        for script, arguments, data in operations:
            with self.subTest(script=script, arguments=arguments):
                done = subprocess.run([sys.executable, "-IB", str(SKILL / "scripts" / script), *arguments],
                                      input=data, capture_output=True, timeout=20)
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertRegex(done.stderr.decode(), r"template|approval|fingerprint")
                self.assertFalse(output.exists())

    def test_same_version_resave_cannot_approve_work_absent_from_the_pdf(self):
        self.write_plan(current_form=True)
        self.ledger.write_bytes(b"# Ledger\n")
        html = self.plan.read_bytes().replace(b"Sample plan", b"Move invoices")
        planstate.run(self.project, "plan", html)
        browser = self.base / "fixture-browser"
        browser.write_text('#!/bin/sh\nfor arg do\n case "$arg" in --print-to-pdf=*) '
                           'printf "%s" "%PDF-1.4 Move invoices" > "${arg#--print-to-pdf=}";; esac\ndone\n')
        browser.chmod(0o700)
        pdf = self.plan.with_suffix(".pdf")
        rendered = subprocess.run([sys.executable, "-IB", str(SKILL / "scripts/render_pdf.py"),
                                   str(self.plan), str(pdf)], capture_output=True, check=True,
                                  env=dict(os.environ, V2E_BROWSER=str(browser)))
        planstate.run(self.project, "plan", html.replace(b"Move invoices", b"Move payments"))
        self.fingerprint_plan()
        # Both revisions support an ordinary fingerprint entry. It must never allow
        # the saved source to stand in for the owner's earlier PDF.
        approval = ("Plan fingerprint: " + self.specification["plan_fingerprint"] +
                    "\n## date — PLAN APPROVED v1 — DISPOSABLE FIXTURE CONFIRMED\n").encode()
        args = [sys.executable, "-IB", str(SKILL / "scripts/planstate.py"), "--project",
                str(self.project), "append-ledger"]
        receipt = rendered.stdout.decode().partition("Presentation receipt: ")[2].strip()
        if receipt:
            args += ["--presentation", receipt]
        result = subprocess.run(args, input=approval, capture_output=True)
        self.assertIn(b"Move payments", self.plan.read_bytes())
        self.assertIn(b"Move invoices", pdf.read_bytes())
        self.assertEqual(result.returncode, 1, "Approval accepted the re-saved HTML over an older PDF")
        self.assertIn(b"presentation", result.stderr.lower())
        self.assertNotIn(b"PLAN APPROVED", self.ledger.read_bytes())

    def test_standard_reprint_preserves_approved_pdf_and_map(self):
        if not render_pdf.find_browser():
            self.skipTest("printing the plan and map requires an installed Chrome-family browser")
        self.write_plan(current_form=True)
        self.write_mapping()
        self.ledger.write_bytes(b"# Ledger\n")
        target = self.plan.with_suffix(".pdf")
        project = ["--project", str(self.project)]

        def call(script, *args, data=b""):
            return subprocess.run([sys.executable, "-IB", str(SKILL / "scripts" / script), *args],
                                  input=data, capture_output=True, timeout=90)

        published = call("planstate.py", *project, "plan", data=self.plan.read_bytes())
        self.assertEqual(published.returncode, 0, published.stderr)
        printed = call("render_pdf.py", str(self.plan), str(target))
        self.assertEqual(printed.returncode, 0, printed.stderr)
        receipt = printed.stdout.decode().split("Presentation receipt: ")[1].strip()
        approved = call("planstate.py", *project, "append-ledger", "--presentation", receipt,
                        data="## today — PLAN APPROVED v1 — DISPOSABLE FIXTURE CONFIRMED\n".encode())
        self.assertEqual(approved.returncode, 0, approved.stderr)
        checked = call("planstate.py", *project, "check-approval")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        pdf_before, ledger_before = target.read_bytes(), self.ledger.read_bytes()
        identity = target.stat()

        with self.subTest("owner can print a separate copy"):
            copy = self.base / "owner-copy.pdf"
            exported = call("render_pdf.py", str(self.plan), str(copy))
            self.assertEqual(exported.returncode, 0, exported.stderr)
            self.assertTrue(copy.read_bytes().startswith(b"%PDF-"))
            self.assertNotIn(b"Presentation receipt:", exported.stdout)
            self.assertEqual(target.read_bytes(), pdf_before)
            self.assertEqual(self.ledger.read_bytes(), ledger_before)

        names = self.base / "names.json"
        names.write_text('{"Synthetic private name": "private-name"}', encoding="utf-8")
        attempts = [("standard pair", self.plan, target, []),
                    ("confidential plan", self.plan, target, ["--name-map", str(names)])]
        for path in (self.plan, target):
            variant = path.with_name(path.name.swapcase())
            if variant.is_file() and variant.samefile(path):
                attempts.append(("equivalent spelling of " + path.suffix,
                                 variant if path == self.plan else self.plan,
                                 variant if path == target else target, []))
        for description, source, dest, extra in attempts:
            with self.subTest(description):
                again = call("render_pdf.py", str(source), str(dest), *extra)
                self.assertEqual(again.returncode, 1, again.stdout)
                self.assertRegex(again.stderr.decode().lower(), r"(another|different).*name")
                self.assertNotIn(b"Presentation receipt:", again.stdout)
        with self.subTest("approved PDF and ledger untouched"):
            self.assertEqual(target.stat().st_ino, identity.st_ino)
            self.assertEqual(target.stat().st_mtime_ns, identity.st_mtime_ns)
            self.assertEqual(target.read_bytes(), pdf_before)
            self.assertEqual(self.ledger.read_bytes(), ledger_before)
        with self.subTest("approval check"):
            checked = call("planstate.py", *project, "check-approval")
            self.assertEqual(checked.returncode, 0, checked.stderr)
        with self.subTest("map publication"):
            mapped = call("render_map.py", *project)
            self.assertEqual(mapped.returncode, 0, mapped.stderr)
            self.assertTrue(self.pdf.read_bytes().startswith(b"%PDF-"))

    def test_approval_follows_the_presented_pair_across_saves_failures_and_reprints(self):
        self.write_plan(current_form=True)
        plan = self.plan.read_bytes()
        self.ledger.write_bytes(b"# Ledger\n")
        target = self.plan.with_suffix(".pdf")
        approval = "## today — PLAN APPROVED v1 — DISPOSABLE FIXTURE CONFIRMED\n".encode()

        def print_once(ok=True, *, fallback=False):
            def browser_print(command, **kwargs):
                if ok:
                    dest = next(arg.split("=", 1)[1] for arg in command if arg.startswith("--print-to-pdf="))
                    Path(dest).write_bytes(b"%PDF-1.4 fixture invoice plan")
                return subprocess.CompletedProcess(command, 0 if ok else 1, b"", b"")
            output = io.StringIO()
            with mock.patch.object(render_pdf, "find_browser", return_value=None if fallback else "/fixture"), \
                    mock.patch.object(render_pdf, "subprocess", wraps=subprocess) as browser, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                browser.run.side_effect = browser_print
                code = render_pdf.main(["render_pdf.py", str(self.plan), str(target)])
            self.assertEqual(code, 3 if fallback else 0 if ok else 1, output.getvalue())
            return output.getvalue().partition("Presentation receipt: ")[2].strip()

        def approve(receipt):
            planstate.run(self.project, "append-ledger", approval, presentation=receipt)

        first = print_once()
        original = target.read_bytes()
        planstate.run(self.project, "plan", plan.replace(b"Sample plan", b"Altered plan"))
        with self.assertRaisesRegex(planstate.Fail, "presentation|fingerprint"):
            approve(first)
        self.assertEqual(target.read_bytes(), original)
        second = print_once()
        with self.assertRaisesRegex(planstate.Fail, "presentation"):
            approve(first)
        print_once(ok=False)
        with self.assertRaisesRegex(planstate.Fail, "presentation"):
            approve(second)
        self.assertEqual(target.read_bytes(), original)
        before_failed_guard = print_once()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(render_pdf.main(["render_pdf.py", str(self.plan), str(target),
                                              "--name-map", str(self.base / "missing-map")]), 1)
        with self.assertRaisesRegex(planstate.Fail, "presentation"):
            approve(before_failed_guard)
        third = print_once()
        target.write_bytes(b"%PDF-substituted")
        with self.assertRaisesRegex(planstate.Fail, "PDF changed"):
            approve(third)
        before_failed_fenced_print = print_once()
        planstate.run(self.project, "append-ledger", b"Owner note with an unfinished quotation:\n```text\n")
        print_once(ok=False)
        planstate.run(self.project, "append-ledger", b"```\n")
        with self.assertRaisesRegex(planstate.Fail, "presentation"):
            approve(before_failed_fenced_print)
        final = print_once()
        approve(final)
        planstate.run(self.project, "check-approval")
        ledger_before = self.ledger.read_bytes()
        guidance = "Put the original approved PDF back, or publish the next plan version"
        target.write_bytes(b"%PDF-after-approval")
        with self.assertRaisesRegex(planstate.PublicFormError, guidance):
            planstate.run(self.project, "check-approval")
        target.unlink()
        names = self.base / "private.json"
        names.write_text('{"Example client": "private-client"}', encoding="utf-8")
        for options in ([], ["--name-map", str(names)]):
            with self.subTest(missing_approved_pdf=options):
                output = io.StringIO()
                with contextlib.redirect_stderr(output):
                    code = render_pdf.main(["render_pdf.py", str(self.plan), str(target), *options])
                self.assertEqual(code, 1)
                self.assertIn(guidance, output.getvalue())
                self.assertFalse(target.exists())
                self.assertEqual(self.ledger.read_bytes(), ledger_before)
        target.write_bytes(original)
        planstate.run(self.project, "check-approval")
        # The documented no-browser path records the HTML and ignores an older PDF.
        planstate.run(self.project, "plan", plan.replace(b"Plan version 1", b"Plan version 2"))
        html_only = print_once(fallback=True)
        planstate.run(self.project, "append-ledger", approval.replace(b"v1", b"v2"), presentation=html_only)
        planstate.run(self.project, "check-approval")

    def test_review_era_forms_stop_before_printing_publication_or_approval(self):
        base = self.plan.read_text(encoding="utf-8")
        # All three markers were used on the 0.8 development branch. A copy can also lose its class.
        marked = [base.replace("<html>", '<html class="v2e-plan-%d">' % version) for version in (2, 3, 4)]
        unmarked = [base.replace("</body>", '<section id="%s"></section></body>' % section)
                    for section in ("access-review", "important-files", "outside-structure")]
        unmarked += [base.replace("</body>", f'<{tag} id="{section}"></{tag}></body>')
                     for tag, section in (("div", "important-files"), ("SECTION", "Access-Review"),
                                          ("article", "OUTSIDE-STRUCTURE"), ("div", "KeY-NoTiCe"))]
        for retired in marked + unmarked:
            self.plan.write_text(retired, encoding="utf-8")
            self.fingerprint_plan()
            self.write_mapping()
            self.write_ledger("PLAN APPROVED v1", "DISPOSABLE FIXTURE CONFIRMED")
            approved = self.ledger.read_bytes()
            output = self.base / 'reprint.pdf'
            commands = [
                ("render_pdf.py", [str(self.plan), str(output)], b""),
                ("render_map.py", ["--project", str(self.project)], b""),
                ("planstate.py", ["--project", str(self.project), "check-approval"], b""),
                ("planstate.py", ["--project", str(self.project), "plan"], retired.encode()),
                ("planstate.py", ["--project", str(self.project), "append-ledger"],
                 "## date — PLAN APPROVED v1 — confirmed\n".encode()),
            ]
            for script, args, payload in commands:
                with self.subTest(script=script, operation=args[-1]):
                    done = subprocess.run([sys.executable, "-IB", str(SKILL / "scripts" / script), *args],
                                          input=payload, capture_output=True, timeout=15)
                    self.assertNotEqual(done.returncode, 0)
                    self.assertRegex(done.stderr.decode(), r"earlier version.*[Nn]ew plan")
                    self.assertNotIn(b"Traceback", done.stderr)
                    self.assertEqual(self.plan.read_text(encoding="utf-8"), retired)
                    self.assertEqual(self.ledger.read_bytes(), approved)
                    self.assertFalse(output.exists())
                    self.assertFalse(self.html.exists())
                    self.assertFalse(self.pdf.exists())
