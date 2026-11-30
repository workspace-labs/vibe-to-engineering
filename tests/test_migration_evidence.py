"""A terminal outcome is evidence only for the recorded run and its verified final checkpoint."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from support import Fixture, ROOT, STATE, write

SCRIPTS = ROOT / "skills/vibe-to-engineering/scripts"
with mock.patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
    import migration_evidence as evidence
    from mapledger import phase_states

GREEN, FAILURES, GAPS = evidence.FINAL_OUTCOMES
APPROVED = "## 2031-03-12 15:00 UTC — PLAN APPROVED v1 — DISPOSABLE FIXTURE CONFIRMED\n"
GAP = "Not verified (accepted by the owner): print export — run a printer check"
ACCEPTED = "Verification Warning: ACCEPTED BY OWNER — print export\n"
FINGERPRINT = "a" * 40
PRESENTED = "Plan fingerprint: " + FINGERPRINT + "\n"
COMPLETE = "## date — PHASE 1 COMPLETE — finished\n"
FAILED = "Still failing (approved at the baseline): smoke — 2 failed (baseline: 2)"


def terminal(event, baseline, final, details=()):
    return ("## 2031-03-12 15:20 UTC — " + event + " — complete\n"
            + "Baseline checkpoint: " + baseline + "\nFinal checkpoint: " + final + "\n"
            + "".join(row + "\n" for row in details))


class EvidenceLedger(unittest.TestCase):
    def test_unsupported_platform_refuses_before_inspecting_the_project(self):
        with mock.patch.object(sys, "platform", "win32"), contextlib.redirect_stderr(io.StringIO()) as error, \
                mock.patch.object(evidence.checkpoint, "resolve_project", side_effect=AssertionError("accessed project")):
            self.assertEqual(evidence.main(["--project", "fixture"]), 1)
        self.assertIn("macOS-only", error.getvalue())

    def test_second_run_uses_actual_labels_and_exact_outcome_with_both_exceptions(self):
        ledger = (APPROVED + terminal(GREEN, "00-baseline", "01-final") + APPROVED + ACCEPTED
                  + terminal(FAILURES, "r2-00-baseline", "r2-17-final", (FAILED, GAP)))
        self.assertEqual(evidence.recorded_outcome(ledger),
                         ("r2-00-baseline", "r2-17-final", "\n".join([FAILURES, FAILED, GAP])))
        with self.assertRaisesRegex(evidence.Fail, "this run"):
            evidence.recorded_outcome(ledger.replace("r2-", ""))

    def compare_readers(self, ledger, map_status, evidence_outcome=None, version="1"):
        if map_status is None:
            with self.assertRaisesRegex(evidence.Fail, "open verification warning"):
                phase_states(ledger, version, FINGERPRINT, [1])
        else:
            self.assertEqual(phase_states(ledger, version, FINGERPRINT, [1]).outcome, map_status)
        if evidence_outcome is None:
            with self.assertRaises(evidence.Fail):
                evidence.recorded_outcome(ledger)
        else:
            self.assertEqual(evidence.recorded_outcome(ledger)[2], evidence_outcome)

    def test_both_readers_include_decisions_before_first_approval(self):
        run = PRESENTED + APPROVED + COMPLETE
        green = terminal(GREEN, "00-baseline", "03-final")
        for decision, status in (("Verification Warning: OPEN — print export\n", None),
                                 (ACCEPTED, "Complete with accepted gaps")):
            with self.subTest(decision=decision):
                self.compare_readers(decision + run + green, status)
        self.compare_readers(ACCEPTED + run + terminal(GAPS, "00-baseline", "03-final", (GAP,)),
                             "Complete with accepted gaps", GAPS + "\n" + GAP)

    def test_both_readers_count_new_decisions_after_stop_and_clear_prior_run(self):
        old = "Verification Warning: OPEN — previous run\n" + PRESENTED + APPROVED
        stopped = old + "## date — MIGRATION STOPPED — stopped\n"
        run = PRESENTED + APPROVED + COMPLETE + terminal(GREEN, "r2-00-baseline", "r2-07-final")
        self.compare_readers(stopped + run, "All green", GREEN)
        for preamble, status in (("Verification Warning: OPEN — print export\n", None),
                                 ("## date — INSPECT — ready\n" + ACCEPTED, "Complete with accepted gaps")):
            with self.subTest(preamble=preamble):
                self.compare_readers(stopped + preamble + run, status)

    def test_both_readers_separate_previous_outcome_body_from_new_run(self):
        first = (PRESENTED + APPROVED + COMPLETE
                 + terminal(GAPS, "00-baseline", "03-final", (ACCEPTED.rstrip(), GAP)))
        new = PRESENTED + APPROVED + COMPLETE + terminal(GREEN, "r2-00-baseline", "r2-06-final")
        self.compare_readers(first + new, "All green", GREEN)
        self.compare_readers(first + "## date — INSPECT — next run\n" + ACCEPTED + new,
                             "Complete with accepted gaps")

    def test_both_readers_retain_and_close_warning_through_revised_approval(self):
        revised = (ACCEPTED + PRESENTED + APPROVED + PRESENTED + APPROVED.replace("v1", "v2")
                   + COMPLETE)
        green = terminal(GREEN, "00-baseline", "08-final")
        self.compare_readers(revised + green, "Complete with accepted gaps", version="2")
        self.compare_readers(revised + "Verification Warning: CLOSED — print export\n" + green,
                             "All green", GREEN, version="2")

    def test_one_gap_detail_per_exact_behavior_including_dashes(self):
        # The check text can also contain the separator. Only known labels identify a decision.
        accepted = ACCEPTED + "Verification Warning: ACCEPTED BY OWNER — print export — landscape\n"
        closed = "Verification Warning: CLOSED — print export — old mode\n"
        run = PRESENTED + APPROVED + accepted + closed + COMPLETE
        long_gap = "Not verified (accepted by the owner): print export — landscape — print A4 — rotated"
        def end(rows):
            return terminal(GAPS, "00-baseline", "08-final", rows)

        both = [long_gap, GAP]
        self.compare_readers(run + end(both), "Complete with accepted gaps", "\n".join([GAPS] + both))
        for label, rows in (("missing", [GAP]), ("duplicate", [*both, GAP]),
                            ("wrong label with similar spelling", [*both, GAP.replace("print export", "print exports")]),
                            ("closed label sharing a prefix", [*both, GAP.replace("print export", "print export — old mode")]),
                            ("missing check on longer label", [GAP, long_gap.split(" — print A4")[0] + " — "])):
            with self.subTest(problem=label):
                self.compare_readers(run + end(rows), "Complete with accepted gaps")
        # A closed behavior must not count as its shorter, accepted prefix.
        only_short = PRESENTED + APPROVED + ACCEPTED + closed + COMPLETE
        with self.subTest(problem="only listed row belongs to the longer closed behavior"):
            self.compare_readers(only_short + end([GAP.replace("print export", "print export — old mode")]),
                                 "Complete with accepted gaps")

    def test_gap_without_recorded_owner_decision_refuses_evidence(self):
        for heading, details, status in ((GAPS, [GAP], "Complete with accepted gaps"),
                                         (FAILURES, [FAILED, GAP], "Complete with approved failures and accepted gaps")):
            with self.subTest(heading=heading):
                ledger = PRESENTED + APPROVED + COMPLETE + terminal(heading, "00-baseline", "03-final", details)
                self.compare_readers(ledger, status)
                with self.assertRaisesRegex(evidence.Fail, "ACCEPTED BY OWNER"):
                    evidence.recorded_outcome(ledger)

    def test_missing_duplicate_identical_cross_run_and_fenced_labels_refused(self):
        original = APPROVED + terminal(GREEN, "00-baseline", "09-final")
        for ledger, message in (
                (original.replace("Final checkpoint:", "A reference to"), "both"),
                (original + "Final checkpoint: 09-final\n", "more than one"),
                (original.replace("09-final", "00-baseline"), "same"),
                (original.replace("09-final", "r2-09-final"), "this run"),
                (original.replace("Final checkpoint:", "```\nFinal checkpoint:") + "```\n", "both")):
            with self.subTest(reason=message), self.assertRaisesRegex(evidence.Fail, message):
                evidence.recorded_outcome(ledger)

    def test_no_outcome_after_stop_or_new_run_and_no_upgrade_of_accepted_gaps(self):
        complete = APPROVED + ACCEPTED + terminal(GAPS, "00-baseline", "02-final", (GAP,))
        self.assertEqual(evidence.recorded_outcome(complete)[2], GAPS + "\n" + GAP)
        for ledger in (APPROVED, complete + APPROVED, complete + "## now — MIGRATION STOPPED — stopped",
                       complete.replace(GAPS, GREEN), complete.replace(GAP + "\n", ""),
                       complete.replace(APPROVED, APPROVED + "Verification Warning: OPEN — export\n")):
            with self.subTest(ledger=ledger), self.assertRaises(evidence.Fail):
                evidence.recorded_outcome(ledger)


@unittest.skipUnless(sys.platform == "darwin", "requires native guarded checkpoint and state operations")
class EvidencePublication(Fixture):
    def prepare(self):
        project = self.tmp / "project"
        write(project / "old.txt", b"first\nsecond\n")
        write(project / ".env", b"SYNTHETIC=unread\n")
        write(project / ".gitignore", b"ignored.key\n")
        write(project / "ignored.key", b"fake ignored input\n")
        self.tool(project, "create", "r2-00-baseline")
        (project / "old.txt").rename(project / "renamed.txt")
        self.tool(project, "create", "r2-09-final")
        state = project / STATE
        ledger = (APPROVED + terminal(GREEN, "00-baseline", "01-final") + APPROVED + ACCEPTED
                  + terminal(GAPS, "r2-00-baseline", "r2-09-final", (GAP,)))
        write(state / evidence.planstate.LEDGER, ledger.encode())
        return project, state

    def call(self, project):
        out = io.StringIO()
        with mock.patch.dict(os.environ, self.env, clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = evidence.main(["--project", str(project)])
        return code, out.getvalue()

    def test_missing_checkpoint_unverified_and_protected_file_drift_refused(self):
        project, state = self.prepare()
        ledger = state / evidence.planstate.LEDGER
        record = ledger.read_bytes()
        ledger.write_bytes(record.replace(b"r2-09-final", b"r2-10-final"))
        self.assertIn("no checkpoint named", self.call(project)[1])
        ledger.write_bytes(record)
        self.assertIn("verify the recorded final", self.call(project)[1])
        self.tool(project, "verify", "r2-09-final")
        secret = project / ".env"
        old = secret.stat()
        write(secret, b"SYNTHETIC=change\n")
        os.utime(secret, ns=(old.st_atime_ns, old.st_mtime_ns))
        code, output = self.call(project)
        self.assertNotEqual(code, 0)
        self.assertIn("current project differs", output)
        self.assertEqual(ledger.read_bytes(), record)
        self.assertFalse((state / evidence.HTML).exists())

    def test_final_uses_one_disk_record_and_refuses_a_verified_checkpoint_without_it(self):
        project, state = self.prepare()
        ref = "refs/checkpoints/r2-09-final"
        message = self.store_git(project, "show", "-s", "--format=%B", ref)
        records = [line.split(": ", 1)[0] for line in message.splitlines() if line.startswith("evidence-disk-")]
        self.assertEqual(records, ["evidence-disk-v1"])
        # An ordinary checkpoint of the same files has no final disk fingerprint.
        self.tool(project, "create", "r2-10-phase-1")
        self.store_git(project, "update-ref", ref, "refs/checkpoints/r2-10-phase-1")
        self.tool(project, "verify", "r2-09-final")
        code, output = self.call(project)
        self.assertNotEqual(code, 0)
        self.assertIn("the final checkpoint has no on-disk evidence fingerprint", output)
        self.assertFalse((state / evidence.HTML).exists())

    def test_evidence_page_reports_browser_signals_in_public_and_confidential_mode(self):
        project, state = self.prepare()
        self.tool(project, "verify", "r2-09-final")
        def emit_previous(argv, names, *, project):
            Path(argv[2]).write_bytes(b"%PDF-previous")
            return 0
        with mock.patch.object(evidence.render_pdf, "render_plan", side_effect=emit_previous):
            self.assertEqual(self.call(project)[0], 0)
        previous = (state / evidence.HTML).read_bytes()
        name_map = self.tmp / "names.json"
        name_map.write_text('{"private browser log":"private-log"}', encoding="utf-8")
        for status in (-9, 9):
            for confidential in (False, True):
                args = ["--project", str(project)]
                if confidential:
                    args += ["--name-map", str(name_map)]
                output = io.StringIO()
                with self.subTest(status=status, confidential=confidential), \
                        mock.patch.dict(os.environ, self.env, clear=True), \
                        mock.patch.object(evidence.render_pdf, "find_browser", return_value="/fixture/browser"), \
                        mock.patch.object(evidence.render_pdf, "subprocess", wraps=subprocess) as browser, \
                        contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    browser.run.return_value = subprocess.CompletedProcess([], status, b"", b"private browser log")
                    self.assertEqual(evidence.main(args), 1, output.getvalue())
                    browser.run.assert_called_once()
                    self.assertEqual((state / evidence.HTML).read_bytes(), previous)
                    self.assertEqual((state / evidence.PDF).read_bytes(), b"%PDF-previous")
                    self.assertEqual("private browser log" in output.getvalue(), not confidential)
                    self.assertEqual(output.getvalue().count("Chrome may be blocked by a sandbox."), int(status < 0))

    def test_real_pair_pipeline_excludes_secret_reads_and_retains_html_on_print_failure(self):
        project, state = self.prepare()
        self.tool(project, "verify", "r2-09-final")
        ledger = state / evidence.planstate.LEDGER
        original = ledger.read_bytes()
        write(state / evidence.HTML, b"old previous run")
        write(state / evidence.PDF, b"%PDF-old previous run")
        write(state / evidence.planstate.PLAN, b"approved plan bytes\n")
        oid = self.store_git(project, "rev-parse", "refs/checkpoints/r2-09-final:.env")
        original_git = evidence.git
        def guarded_git(args, **kwargs):
            if args[:2] == ["cat-file", "blob"]:
                self.assertNotEqual(args[-1], oid, "evidence opened the secret blob")
            return original_git(args, **kwargs)

        def fail_print(argv, names, *, project):
            print("fixture renderer unavailable", file=sys.stderr)
            return 1

        with mock.patch.object(evidence, "git", side_effect=guarded_git), \
                mock.patch.object(evidence.checkpoint, "fingerprint_key", side_effect=AssertionError("opened HMAC key")), \
                mock.patch.object(evidence.checkpoint, "snapshot", side_effect=AssertionError("read live contents")), \
                mock.patch.object(evidence.render_pdf, "render_plan", side_effect=fail_print):
            code, output = self.call(project)
        self.assertNotEqual(code, 0)
        self.assertIn("Evidence page: NOT CREATED — fixture renderer unavailable", output)
        self.assertFalse((state / evidence.PDF).exists())
        html = (state / evidence.HTML).read_text(encoding="utf-8")
        for detail in (GAPS, GAP, "r2-00-baseline", "r2-09-final", "renamed.txt", "not read"):
            self.assertIn(detail, html)
        self.assertNotIn("SYNTHETIC=unread", html)
        self.assertEqual(ledger.read_bytes(), original)
        self.assertEqual((state / evidence.planstate.PLAN).read_bytes(), b"approved plan bytes\n")

        def emit_pdf(argv, names, *, project):
            self.assertEqual(Path(argv[1]).read_bytes(), html.encode())
            self.assertEqual(project, state.parent)
            Path(argv[2]).write_bytes(b"%PDF-fixture")
            return 0

        with mock.patch.object(evidence.render_pdf, "render_plan", side_effect=emit_pdf):
            self.assertEqual(self.call(project)[0], 0)
        self.assertEqual((state / evidence.PDF).read_bytes(), b"%PDF-fixture")

    def test_changed_project_during_render_and_linked_destination_refused(self):
        project, state = self.prepare()
        self.tool(project, "verify", "r2-09-final")
        other = self.tmp / "other.pdf"
        other.write_bytes(b"preserved")
        os.link(other, state / evidence.PDF)
        with mock.patch.object(evidence, "printed_bytes", side_effect=AssertionError("printed to a linked file")):
            self.assertIn("single", self.call(project)[1])
        self.assertEqual(other.read_bytes(), b"preserved")
        (state / evidence.PDF).unlink()
        def mutate(*_):
            write(project / "extra", b"appeared during rendering")
            return b"%PDF-fixture"
        with mock.patch.object(evidence, "printed_bytes", side_effect=mutate):
            self.assertIn("current project differs", self.call(project)[1])
        self.assertFalse((state / evidence.PDF).exists())

    def test_corrupt_stored_bytes_and_an_unverified_replacement_label_refused(self):
        project, state = self.prepare()
        self.tool(project, "verify", "r2-09-final")
        self.damage(project, "r2-00-baseline", "old.txt", b"wrong")
        self.assertIn("recorded object ID", self.call(project)[1])
        self.assertFalse((state / evidence.HTML).exists())
        self.store_git(project, "update-ref", "refs/checkpoints/r2-09-final", "refs/checkpoints/r2-00-baseline")
        self.assertIn("verify the recorded final", self.call(project)[1])

    def test_old_pdf_is_restored_if_publication_of_new_html_is_interrupted(self):
        project, state = self.prepare()
        self.tool(project, "verify", "r2-09-final")
        write(state / evidence.HTML, b"previous page")
        write(state / evidence.PDF, b"%PDF-previous")
        with mock.patch.object(evidence.planstate, "exchange", side_effect=OSError("interrupted")):
            self.assertIn("interrupted", self.call(project)[1])
        self.assertEqual((state / evidence.PDF).read_bytes(), b"%PDF-previous")
        self.assertEqual((state / evidence.HTML).read_bytes(), b"previous page")
