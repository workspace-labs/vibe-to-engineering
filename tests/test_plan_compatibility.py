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
    def exercise_current_plan(self, replacement, *, valid):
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
                    previous_ledger = self.ledger.read_bytes()
                    command = [sys.executable, "-IB", str(SKILL / "scripts" / script)] + args
                    if confidential:
                        command += ["--name-map", str(name_map)]
                    done = subprocess.run(command, input=payload, capture_output=True, env=env, timeout=30)
                    if valid:
                        self.assertEqual(done.returncode, 0, done.stderr)
                    else:
                        self.assertEqual(done.returncode, 1, done.stderr)
                        self.assertIn(b"This plan is missing the required scope sentence. "
                                      b"Restore the sentence from the current plan template.", done.stderr)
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
        self.assertEqual(self.plan.read_bytes(), original)

    def test_review_era_forms_stop_before_printing_publication_or_approval(self):
        base = self.plan.read_text(encoding="utf-8")
        # All three markers were used on the 0.8 development branch. A copy can also lose its class.
        marked = [base.replace("<html>", '<html class="v2e-plan-%d">' % version) for version in (2, 3, 4)]
        unmarked = [base.replace("</body>", '<section id="%s"></section></body>' % section)
                    for section in ("access-review", "important-files", "outside-structure")]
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
