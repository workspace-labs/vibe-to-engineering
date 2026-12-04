"""An approved map matches the plan, its source allocations and subsequent ledger decisions."""
import contextlib
from copy import deepcopy
import io
import hashlib
import json
import os
import re
import sys
import unittest
from unittest import mock

from map_fixture import ALL_GREEN, APPROVAL, MapCommandFixture, MapFixture, PDF_FIXTURE, SCRIPTS


class MapApproval(MapCommandFixture, unittest.TestCase):
    def test_stale_fingerprint_preserves_existing_map_outputs(self):
        self.html.write_bytes(b"existing map HTML")
        self.pdf.write_bytes(PDF_FIXTURE)
        with self.plan.open("ab") as handle:
            handle.write(b"<!-- edited after approval -->")
        self.assert_refuses("fingerprint", "hash")

    def test_requires_an_approval_heading_for_the_version(self):
        self.write_ledger("PLAN APPROVED v10", body="### PLAN APPROVED v1\n\nQuoted `PLAN APPROVED v1`.")
        self.assert_refuses("approval", "approved")

    def test_phase_number_and_title_must_both_match_the_plan(self):
        phase = self.specification["phases"][1]
        for key, different in (("number", 3), ("title", "Unexpected title")):
            with self.subTest(field=key):
                previous = phase[key]
                phase[key] = different
                self.write_mapping()
                self.assert_refuses("phase")
                phase[key] = previous

    def test_mapped_path_requires_a_complete_match_in_the_plan(self):
        self.specification["phases"][0]["files"][0]["path"] = "src/decoy.py"
        self.write_mapping()
        self.assert_refuses("src/decoy.py", "plan")

    def test_old_source_coverage_refuses_overlap_gap_and_open_ends(self):
        parts = self.specification["sources"][0]["parts"]
        cases = ((1, "from", 12), (1, "from", 14), (0, "from", 2), (1, "to", 19), (1, "to", 21))
        for part, key, boundary in cases:
            with self.subTest(part=part, field=key, boundary=boundary):
                previous = parts[part][key]
                parts[part][key] = boundary
                self.write_mapping()
                self.assert_refuses("part", "range", "coverage", "cover", "overlap", "gap")
                parts[part][key] = previous

    def test_every_part_is_known_and_mapped_to_a_file(self):
        link = self.specification["phases"][1]["files"][0]["from"][0]
        for part in ("flow", "unknown"):
            with self.subTest(part=part):
                link["part"] = part
                self.write_mapping()
                self.assert_refuses("part", "mapped", "used", "unknown")

    def test_refuses_inverted_planned_line_range(self):
        self.specification["phases"][0]["files"][0]["lines_low"] = 16
        self.write_mapping()
        self.assert_refuses("line", "range")

    def test_refuses_a_bad_checkpoint_state_guard_file(self):
        (self.state / ".gitignore").write_bytes(b"wrong\n")
        self.assert_refuses(".gitignore", "state ignore")

    def test_refuses_a_linked_state_folder(self):
        outside = self.base / "elsewhere"
        self.state.rename(outside)
        previous = sorted(path.name for path in outside.iterdir())
        with self.fixture_link(self.state, outside, directory=True):
            self.assert_refuses("link", "state")
        self.assertEqual(sorted(path.name for path in outside.iterdir()), previous)

    def test_refuses_linked_map_input_and_output(self):
        elsewhere = self.base / "outside.json"
        self.mapping.rename(elsewhere)
        original = elsewhere.read_bytes()
        with self.fixture_link(self.mapping, elsewhere):
            self.assert_refuses("link", "migration-map.json")
        self.mapping.unlink()
        self.write_mapping()
        with self.fixture_link(self.pdf, elsewhere):
            self.assert_refuses("link", "migration-map.pdf")
        self.assertEqual(elsewhere.read_bytes(), original)

    def test_refuses_a_nonregular_output_destination(self):
        self.html.mkdir()
        self.assert_refuses("regular", "migration-map.html")

    def test_ledger_uses_current_run_headings_only(self):
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "MIGRATION STOPPED", APPROVAL,
                          "PLAN APPROVED v2", "PHASE 1 STARTED")
        self.assert_refuses("current approval")
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "MIGRATION STOPPED", APPROVAL,
                          "PHASE 1 STARTED",
                          body="PHASE 2 COMPLETE\n\n### PHASE 2 FAILED\n\n```\n## PHASE 2 COMPLETE\n```\n")
        text = self.map_text()
        self.assert_states(text, "Now", "Waiting")
        self.assertNotRegex(text, r">\s*Stopped\s*<")

    def test_fix_f1_carries_completed_phases_through_plan_revisions(self):
        self.seed_approved_copy()
        original_fingerprint = self.specification["plan_fingerprint"]
        self.specification["plan_version"] = "2"
        self.write_plan()
        self.write_mapping()
        revised = "PLAN APPROVED v2"
        fingerprints = {APPROVAL: original_fingerprint, revised: self.specification["plan_fingerprint"]}
        (self.project / "src" / "flow.py").write_text("def flow():\n    return 1\n", encoding="utf-8")
        completed = (APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE")

        with self.subTest("previously completed phase"):
            self.write_ledger(*completed, revised, fingerprints=fingerprints)
            text = self.map_text()
            self.assert_states(text, "Done", "Waiting")
            self.assertIn("Actual: 2", self.phase_card(text, 1))
            self.assertIn("1 of 2", text)
            self.assertIn("Phase 2 approval", text)

        with self.subTest("phase removed from the revised plan"):
            self.write_ledger(*completed, "PHASE 3 STARTED", revised, fingerprints=fingerprints)
            self.assert_states(self.map_text(), "Done", "Waiting")
            self.write_ledger(*completed, revised, "PHASE 3 STARTED", fingerprints=fingerprints)
            self.assert_refuses("phase", "plan")

        for terminal in (
            "MIGRATION STOPPED",
            "VIBE-TO-ENGINEERING — ALL GREEN",
            "VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES",
            "VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS",
        ):
            with self.subTest(previous_run_ended=terminal):
                self.write_ledger(*completed, terminal, revised, fingerprints=fingerprints)
                text = self.map_text()
                self.assert_states(text, "Waiting", "Waiting")
                self.assertNotRegex(text, r">\s*Stopped\s*<")
                self.assertIn("Prepare baseline", text)

    def test_fix_f2_refuses_an_omitted_planned_new_file(self):
        phases = self.specification["phases"]
        flow, records = (phase["files"][0] for phase in phases)
        records["from"].extend(flow["from"])
        self.write_plan()
        self.write_ledger(APPROVAL)
        phases[0]["files"].pop()
        self.write_mapping()
        self.assert_refuses("planned new file is missing from the map: src/flow.py")

    def test_fix_f3_requires_plan_version_and_fingerprint_from_its_approval(self):
        with self.plan.open("ab") as plan:
            plan.write(b"<!-- edited after approval -->")
        self.fingerprint_plan()
        self.write_mapping()
        current = self.specification["plan_fingerprint"]
        with self.subTest("unapproved edit and new map hash"):
            self.assert_refuses("fingerprint")

        with self.subTest("hash only before the preceding approval"):
            self.write_ledger("PLAN APPROVED v0", APPROVAL, fingerprints={"PLAN APPROVED v0": current})
            self.assert_refuses("fingerprint")

        with self.subTest("hash only after approval"):
            self.write_ledger(APPROVAL, body="Plan fingerprint: `%s`\n" % current, fingerprints={})
            self.assert_refuses("fingerprint")

        with self.subTest("hash embedded in a longer word"):
            self.write_ledger(APPROVAL, fingerprints={APPROVAL: current + "0"})
            self.assert_refuses("fingerprint")

        with self.subTest("visible plan version differs"):
            self.write_plan(version="2")
            self.write_mapping()
            self.write_ledger(APPROVAL)
            self.assert_refuses("version")

    def test_fix_f4_requires_map_links_to_match_approved_evidence(self):
        flow = self.specification["phases"][0]["files"][0]
        records = self.specification["phases"][1]["files"][0]
        records["from"].append({"part": "flow", "exact": True})
        self.write_plan(evidence={flow["path"]: "exact",
                                  records["path"]: "not yet exact: one split boundary remains"})
        self.write_ledger(APPROVAL)
        self.write_mapping()
        with self.subTest("mixed links match a not yet exact row"):
            self.assert_states(self.map_text(), "Waiting", "Waiting")

        for file, invalid in ((flow, False), (records, True)):
            link = file["from"][0]
            original = link["exact"]
            with self.subTest(path=file["path"], exact=invalid):
                link["exact"] = invalid
                self.write_mapping()
                self.assert_refuses("evidence", "exact", file["path"])
            link["exact"] = original

        with self.subTest("unrecognized evidence"):
            self.write_plan(evidence={records["path"]: "reviewed"})
            self.write_mapping()
            self.write_ledger(APPROVAL)
            self.assert_refuses("evidence", records["path"])

    def test_fix_f5_verifies_listed_source_counts_before_the_first_phase_starts(self):
        source = self.specification["sources"][0]
        last_part = source["parts"][-1]
        with self.subTest("false source count before starting"):
            source["lines"] = last_part["to"] = 999
            self.write_mapping()
            self.assert_refuses("source", "lines")

        with self.subTest("start in a previous run does not waive verification"):
            self.write_ledger("PLAN APPROVED v0", "PHASE 1 STARTED", "MIGRATION STOPPED", APPROVAL)
            self.assert_refuses("source", "lines")

        source["lines"] = last_part["to"] = 20
        (self.project / "src" / "large.py").write_bytes(b"# after the split\n" * 4)
        self.write_ledger(APPROVAL, "PHASE 1 STARTED")
        self.write_mapping()
        with self.subTest("historic source count after starting"):
            text = self.map_text()
            self.assert_states(text, "Now", "Waiting")
            self.assertIn("20 lines today", text)

        with self.subTest("source missing from the plan after starting"):
            source["path"] = "src/unplanned.py"
            (self.project / source["path"]).write_bytes(b"# unplanned\n" * 20)
            self.write_mapping()
            self.assert_refuses("source", "plan")

    def test_fix_g1_refuses_changed_completed_phases(self):
        original = deepcopy(self.specification)
        self.seed_approved_copy()
        for version, change in enumerate(("retitle", "swap", "file set"), start=2):
            with self.subTest(change=change):
                self.specification = deepcopy(original)
                phases = self.specification["phases"]
                if change == "retitle":
                    phases[0]["title"] = "Different unbuilt work"
                elif change == "swap":
                    phases.reverse()
                    phases[0]["number"], phases[1]["number"] = 1, 2
                else:
                    phases[0]["files"][0]["path"] = "src/new-unbuilt-file.py"
                self.approve_revision_after_phase_one(original["plan_fingerprint"], version=str(version))
                self.assert_refuses("phase 1")

    def test_fix_g1_refuses_missing_completed_phase_approved_copy(self):
        original = deepcopy(self.specification)
        with self.subTest("earlier version"):
            self.approve_revision_after_phase_one(original["plan_fingerprint"])
            self.assert_refuses("phase 1")
        with self.subTest("current version"):
            self.specification = original
            self.write_plan()
            self.write_mapping()
            self.write_ledger(APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE")
            self.assert_states(self.map_text(), "Done", "Waiting")
            self.assertEqual(json.loads(self.approved_copy().read_bytes()), self.specification)

    def test_removed_completed_phase_stays_allowed_in_revision(self):
        original_fingerprint = self.specification["plan_fingerprint"]
        self.specification["phases"].pop(0)
        source = self.specification["sources"][0]
        source["parts"].pop(0)
        source["parts"][0]["from"] = 1
        self.approve_revision_after_phase_one(original_fingerprint)
        text = self.map_text()
        self.assertNotIn('id="phase-1"', text)
        self.assertRegex(self.phase_card(text, 2), r">\s*Waiting\s*<")
        self.assertIn("Phase 2 approval", text)

    def submit_moved_file_revision(self):
        original_fingerprint = self.specification["plan_fingerprint"]
        self.seed_approved_copy()
        first, second = self.specification["phases"]
        second["files"].append(first["files"].pop())
        self.approve_revision_after_phase_one(original_fingerprint)

    def test_fix_j1_refused_revision_does_not_save_v2_copy(self):
        self.submit_moved_file_revision()
        self.assert_refuses("phase 1 cannot carry completion")

    def test_fix_j1_corrected_revision_renders_after_refusal(self):
        self.submit_moved_file_revision()
        code, output, pdf = self.run_map()
        self.assertNotEqual(code, 0, output)
        self.assertIn("Phase 1 cannot carry completion", output)
        pdf.assert_not_called()

        first, second = self.specification["phases"]
        first["files"].append(second["files"].pop())
        original = json.loads(self.approved_copy("1").read_bytes())
        self.approve_revision_after_phase_one(original["plan_fingerprint"])
        self.assert_states(self.map_text(), "Done", "Waiting")
        self.assertEqual(json.loads(self.approved_copy().read_bytes()), self.specification)

    def test_fix_g1_records_parsed_map_in_write_once_approved_copy(self):
        # The layout supports an unsorted map, but the saved copy must keep its submitted order.
        self.specification["sources"][0]["parts"].reverse()
        self.write_mapping()
        self.map_text()
        archive = self.approved_copy()
        self.assertTrue(archive.is_file(), "rendering an approved map creates its own copy")
        body = archive.read_bytes()
        self.assertEqual(json.loads(body), self.specification)
        before = archive.stat()
        self.mapping.write_text(json.dumps(self.specification, sort_keys=True, indent=2), encoding="utf-8")
        self.map_text()
        self.assertEqual(archive.read_bytes(), body)
        after = archive.stat()
        self.assertEqual((before.st_ino, before.st_mtime_ns), (after.st_ino, after.st_mtime_ns))

    def test_fix_g1_refuses_changed_map_data_for_same_approved_version(self):
        self.seed_approved_copy()
        self.map_text()
        original = deepcopy(self.specification)
        for change in ("estimate", "source part order"):
            with self.subTest(change=change):
                self.specification = deepcopy(original)
                if change == "estimate":
                    self.specification["phases"][0]["files"][0]["lines_low"] = 11
                else:
                    self.specification["sources"][0]["parts"].reverse()
                self.write_mapping()
                self.assert_refuses("version", "approved")

    def test_fix_g1_refuses_linked_approved_copy(self):
        outside = self.base / "outside.json"
        outside.write_text(json.dumps(self.specification), encoding="utf-8")
        before = outside.read_bytes()
        with self.fixture_link(self.approved_copy(), outside):
            self.assert_refuses("link", "approved")
        self.assertEqual(outside.read_bytes(), before)

    def test_fix_g1_refuses_unsafe_plan_version(self):
        version = "1/../elsewhere"
        self.specification["plan_version"] = version
        self.write_plan()
        self.write_mapping()
        self.write_ledger("PLAN APPROVED v" + version)
        self.assert_refuses("version")

    def test_fix_g2_requires_strict_evidence_with_inexact_reason(self):
        for path, value in (
            ("src/flow.py", "exact? guessed, never read"),
            ("src/records.py", "not yet exact"),
            ("src/records.py", "not yet exact:    "),
        ):
            with self.subTest(evidence=value):
                self.write_plan(evidence={path: value})
                self.write_ledger(APPROVAL)
                self.write_mapping()
                self.assert_refuses("evidence", "exact")

    def move_flow_link_to_records(self):
        flow, records = (phase["files"][0] for phase in self.specification["phases"])
        records["from"].append(flow["from"].pop())
        return flow["path"]

    def test_fix_g3_none_means_an_exact_file_without_links(self):
        self.write_plan(old_lines={"src/flow.py": "none"})
        self.write_ledger(APPROVAL)
        self.write_mapping()
        with self.subTest("none with a link"):
            self.assert_refuses("src/flow.py", "link")
        with self.subTest("none without links"):
            path = self.move_flow_link_to_records()
            self.write_plan(old_lines={path: "none"})
            self.write_ledger(APPROVAL)
            self.write_mapping()
            self.assert_states(self.map_text(), "Waiting", "Waiting")

    def test_fix_g3_refuses_exact_file_with_unmapped_old_lines(self):
        path = self.move_flow_link_to_records()
        self.write_plan(old_lines={path: "src/large.py: 1–12"})
        self.write_ledger(APPROVAL)
        self.write_mapping()
        self.assert_refuses("src/flow.py", "link")

    def test_round1_warning_decisions_govern_the_shown_outcome(self):
        self.seed_approved_copy()
        completed = (APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE")
        accepted = "Verification Warning: ACCEPTED BY OWNER — sample behavior"
        for report in (accepted, "Not verified (accepted by the owner): sample behavior — sample check"):
            with self.subTest(report=report):
                self.write_ledger(*completed, ALL_GREEN, body=report + "\n")
                text = self.map_text()
                self.assertIn("<span>Status</span><strong>Complete with accepted gaps</strong>", text)
                self.assertNotIn("All green", text)
        self.write_ledger(*completed, ALL_GREEN, body="Verification Warning: OPEN — sample behavior\n")
        self.assert_refuses("open verification warning")
        self.write_ledger(*completed, ALL_GREEN, body=accepted + "\nStill failing (approved at the baseline): sample check\n")
        self.assertIn("Complete with approved failures and accepted gaps", self.map_text())

    def test_round1_warning_lasts_until_its_own_closure_or_new_run(self):
        self.seed_approved_copy()
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", ALL_GREEN)
        prefix, finish = self.ledger.read_text().split("## 2026-11-21T10:00:03Z")
        accepted = "Verification Warning: ACCEPTED BY OWNER — sample behavior\n"
        full = prefix + accepted + "## 2026-11-21T10:00:03Z" + finish
        self.ledger.write_text(full + "Verification Warning: CLOSED — different behavior\n")
        self.assertIn("Complete with accepted gaps", self.map_text())
        self.ledger.write_text(full + "Verification Warning: CLOSED — sample behavior\n")
        self.assertIn("<span>Status</span><strong>All green</strong>", self.map_text())
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "MIGRATION STOPPED", APPROVAL,
                          "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", ALL_GREEN)
        self.ledger.write_text(self.ledger.read_text().replace("## 2026-11-21T10:00:02Z",
                                                               accepted + "## 2026-11-21T10:00:02Z"))
        self.assertIn("<span>Status</span><strong>All green</strong>", self.map_text())

        next_approval = "## 2026-11-21T10:00:03Z"
        self.ledger.write_text(self.ledger.read_text().replace(next_approval, accepted + next_approval))
        self.assertIn("Complete with accepted gaps", self.map_text())

    def test_round1_final_status_includes_preapproval_and_refuses_late_warning_decisions(self):
        self.seed_approved_copy()
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", ALL_GREEN)
        record = self.ledger.read_text()
        decision = "Verification Warning: ACCEPTED BY OWNER — sample behavior\n"
        self.ledger.write_text(decision + record)
        self.assertIn("Complete with accepted gaps", self.map_text())
        self.ledger.write_text(record + "## 2026-11-21T10:01:00Z — NOTE — recorded\n" + decision)
        self.assert_refuses("follows the final outcome")

    def test_round1_stopped_run_refuses_later_progress_without_a_new_approval(self):
        self.seed_approved_copy()
        for event in ("PHASE 1 COMPLETE", "PHASE 1 FAILED", "PHASE 1 STARTED"):
            with self.subTest(event=event):
                self.write_ledger(APPROVAL, "PHASE 1 STARTED", "MIGRATION STOPPED", event)
                self.assert_refuses("stopped")
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", "MIGRATION STOPPED", ALL_GREEN)
        self.assert_refuses("stopped")
        self.write_ledger(APPROVAL, "MIGRATION STOPPED", "PHASE 1 COMPLETE", APPROVAL)
        self.assert_refuses("approval")

    def test_round1_only_next_unfinished_phase_can_advance(self):
        self.seed_approved_copy()
        for first in ((), ("PHASE 1 STARTED",), ("PHASE 1 STARTED", "PHASE 1 FAILED")):
            for event in ("PHASE 2 STARTED", "PHASE 2 COMPLETE", "PHASE 2 FAILED"):
                with self.subTest(first=first, event=event):
                    self.write_ledger(APPROVAL, *first, event)
                    self.assert_refuses("phase order")
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 STARTED", "PHASE 1 STARTED")
        self.assert_refuses("phase order")
        self.write_ledger(APPROVAL, "PHASE 1 STARTED", "PHASE 1 STARTED")
        self.assert_refuses("already")

        self.specification["plan_version"] = "2"
        self.specification["phases"].reverse()
        self.write_plan()
        self.write_mapping()
        self.write_ledger("PLAN APPROVED v2", "PHASE 2 STARTED")
        self.assert_refuses("phase order")

    def test_fix_g4_finished_map_shows_specific_outcome_and_no_next_stop(self):
        self.seed_approved_copy()
        for event, state in (
            ("ALL GREEN", "All green"),
            ("COMPLETE WITH APPROVED BASELINE FAILURES", "Complete with approved failures"),
            ("COMPLETE WITH ACCEPTED VERIFICATION GAPS", "Complete with accepted gaps"),
        ):
            with self.subTest(event=event):
                self.write_ledger(APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE", "PHASE 2 STARTED",
                                  "PHASE 2 COMPLETE", "VIBE-TO-ENGINEERING — " + event)
                text = self.map_text()
                self.assert_states(text, "Done", "Done")
                self.assertIn("<span>Status</span><strong>%s</strong>" % state, text)
                self.assertIn("<span>Next stop</span><strong>None</strong>", text)

    def test_fix_h1_refuses_outcome_with_a_waiting_now_or_failed_phase(self):
        self.seed_approved_copy()
        for second_phase in ((), ("PHASE 2 STARTED",), ("PHASE 2 STARTED", "PHASE 2 FAILED")):
            with self.subTest(second_phase=second_phase):
                self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", *second_phase, ALL_GREEN)
                self.assert_refuses("final outcome requires every phase to be done")

    def test_fix_h1_refuses_phase_and_restore_events_after_an_outcome(self):
        self.seed_approved_copy()
        for event in ("PHASE 2 STARTED", "PHASE 2 COMPLETE", "PHASE 2 FAILED", "RESTORED 01-phase-1"):
            with self.subTest(event=event):
                self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", ALL_GREEN, event)
                self.assert_refuses("follows the final outcome")

    def test_fix_j4_refuses_stop_after_each_final_outcome(self):
        self.seed_approved_copy()
        for outcome in (
            ALL_GREEN,
            "VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES",
            "VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS",
        ):
            with self.subTest(outcome=outcome):
                self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", outcome,
                                  "MIGRATION STOPPED")
                self.assert_refuses("migration stopped follows the final outcome")

    def test_fix_h1_later_approval_starts_a_new_run_after_outcome(self):
        original_fingerprint = self.specification["plan_fingerprint"]
        self.specification["plan_version"] = "2"
        self.write_plan()
        self.write_mapping()
        revised = "PLAN APPROVED v2"
        fingerprints = {APPROVAL: original_fingerprint, revised: self.specification["plan_fingerprint"]}
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE", ALL_GREEN,
                          revised, "PHASE 1 STARTED", fingerprints=fingerprints)
        text = self.map_text()
        self.assert_states(text, "Now", "Waiting")
        self.assertNotIn("All green", text)

    def validate_plan_map(self):
        plan = self.renderer.PlanEntries(self.plan.read_text(encoding="utf-8"))
        self.renderer.validate_map(self.specification, plan)

    def test_fix_h2_refuses_swapped_ranges_on_exact_rows(self):
        flow, records = (phase["files"][0] for phase in self.specification["phases"])
        records["from"][0]["exact"] = True
        self.write_plan()
        flow["from"], records["from"] = records["from"], flow["from"]
        with self.assertRaisesRegex(self.renderer.Fail, r"old-lines ranges.*src/flow\.py"):
            self.validate_plan_map()

    def test_fix_h2_refuses_partial_or_provisional_ranges_on_exact_rows(self):
        for cell in ("src/large.py: 1–10", "src/large.py: part of 1–12"):
            with self.subTest(cell=cell):
                self.write_plan(old_lines={"src/flow.py": cell})
                with self.assertRaisesRegex(self.renderer.Fail, r"old-lines.*src/flow\.py"):
                    self.validate_plan_map()

    def test_fix_h2_checks_mixed_links_against_plain_and_provisional_ranges(self):
        source = self.specification["sources"][0]
        source["parts"][1]["to"] = 18
        source["parts"].append({"id": "tail", "label": "Tail", "from": 19, "to": 20})
        flow, records = (phase["files"][0] for phase in self.specification["phases"])
        flow["from"].append({"part": "tail", "exact": True})
        records["from"].append({"part": "flow", "exact": True})
        for ranges, reason in (
            ("1–10, part of 13–18", "plain old-lines range"),
            ("1–12, 13–18", "part of old-lines range"),
            ("1–12, part of 10–12", "part of old-lines range"),
            ("1–12, part of 13–18, part of 19–20", "old-lines range has no linked part"),
        ):
            with self.subTest(ranges=ranges):
                self.write_plan(old_lines={records["path"]: "src/large.py: " + ranges})
                with self.assertRaisesRegex(self.renderer.Fail, reason):
                    self.validate_plan_map()
        self.write_plan(old_lines={records["path"]: "src/large.py: 1–12, part of 12–15"})
        self.validate_plan_map()

    def test_fix_h2_checks_ranges_from_two_sources(self):
        self.specification["sources"].append({"path": "src/previous.py", "lines": 9, "parts": [
            {"id": "previous", "label": "Previous", "from": 1, "to": 9},
        ]})
        flow = self.specification["phases"][0]["files"][0]
        flow["from"].append({"part": "previous", "exact": True})
        self.write_plan(old_lines={flow["path"]: "src/large.py: 1–12"})
        with self.assertRaisesRegex(self.renderer.Fail, "old-lines ranges"):
            self.validate_plan_map()
        self.write_plan(old_lines={flow["path"]: "src/large.py: 1–12; src/previous.py: 1-9"})
        self.validate_plan_map()

    def test_fix_h2_refuses_bad_format_unlisted_sources_and_out_of_bounds_lines(self):
        for cell, reason in (
            ("", "invalid old-lines format"),
            ("src/large.py:1–12", "invalid old-lines format"),
            ("src/large.py: 1—12", "invalid old-lines format"),
            ("src/large.py: 1–12;", "invalid old-lines format"),
            ("src/decoy.py.backup: 1–12", "unlisted source"),
            ("src/large.py: 0–12", "outside source"),
            ("src/large.py: 1–21", "outside source"),
            ("src/large.py: 13–12", "outside source"),
        ):
            with self.subTest(cell=cell):
                self.write_plan(old_lines={"src/flow.py": cell})
                with self.assertRaisesRegex(self.renderer.Fail, reason):
                    self.validate_plan_map()

    def test_fix_h2_merges_adjacent_ranges_without_closing_a_gap(self):
        flow = self.specification["phases"][0]["files"][0]
        flow["from"].append({"part": "record", "exact": True})
        self.write_plan(old_lines={flow["path"]: "src/large.py: 1–7, 9–20"})
        with self.assertRaisesRegex(self.renderer.Fail, "old-lines ranges"):
            self.validate_plan_map()
        self.write_plan(old_lines={flow["path"]: "src/large.py: 1–7, 8-20"})
        self.validate_plan_map()

    def map_kept_file(self):
        path = "src/edited.py"
        (self.project / path).write_bytes(b"# existing file\n")
        self.specification["phases"][0]["files"][0]["path"] = path
        return path

    def test_fix_j2_refuses_mapped_file_without_evidence_row(self):
        path = self.map_kept_file()
        self.write_plan(without_evidence=(path,))
        with self.assertRaisesRegex(self.renderer.Fail, r"evidence.*src/edited\.py|src/edited\.py.*evidence"):
            self.validate_plan_map()

    def test_fix_j2_renders_kept_file_with_valid_evidence_row(self):
        path = self.map_kept_file()
        self.write_plan(without_evidence=(path,))
        self.write_ledger(APPROVAL)
        self.write_mapping()
        self.assert_refuses("mapped file is missing a plan evidence row: " + path)

        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()
        self.assertIn(path, self.phase_card(self.map_text(), 1))

    def test_fix_h3_recovers_after_bad_theme_at_approval(self):
        theme = self.home / ".vibe-to-engineering" / "map-theme.css"
        theme.parent.mkdir()
        theme.write_text("</style>", encoding="utf-8")
        code, output, pdf = self.run_map()
        self.assertEqual(code, 1, output)
        self.assertIn("theme", output)
        pdf.assert_not_called()
        recorded_before_phase = self.approved_copy().is_file()
        theme.write_text(":root {}", encoding="utf-8")
        self.write_ledger(APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE")
        self.assert_states(self.map_text(), "Done", "Waiting")
        self.assertTrue(recorded_before_phase)

    def test_fix_h3_first_render_after_phase_one_saves_current_approval(self):
        self.write_ledger(APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE")
        (self.project / "src" / "large.py").write_text("# already split\n", encoding="utf-8")
        (self.project / "src" / "flow.py").write_text("# moved flow\n", encoding="utf-8")
        text = self.map_text()
        self.assert_states(text, "Done", "Waiting")
        self.assertIn("Actual: 1", self.phase_card(text, 1))
        self.assertEqual(json.loads(self.approved_copy().read_bytes()), self.specification)

    def test_fix_h3_ignores_leftover_temporary_approval_file(self):
        stale = self.state / (".v2e-approved-" + "a" * 32 + ".tmp")
        stale.write_bytes(b'{"plan_version":')
        with mock.patch.object(os, "link", wraps=os.link) as publish:
            self.map_text()
        publish.assert_called_once()
        self.assertFalse(stale.exists())
        self.assertEqual(self.approved_copy().stat().st_nlink, 1)

    def test_fix_j3_recovers_approved_copy_after_two_link_hard_stop(self):
        self.seed_approved_copy()
        archive = self.approved_copy()
        stale = self.state / (".v2e-approved-" + "b" * 32 + ".tmp")
        os.link(archive, stale)
        self.assertEqual(archive.stat().st_nlink, 2)

        self.assert_states(self.map_text(), "Waiting", "Waiting")
        self.assertFalse(stale.exists())
        self.assertEqual(archive.stat().st_nlink, 1)
        self.assertEqual(json.loads(archive.read_bytes()), self.specification)

    def test_fix_j3_preserves_look_alike_names_and_nonregular_entries(self):
        for name in (
            ".v2e-approved-abandoned.tmp",
            ".v2e-approved-" + "A" * 32 + ".tmp",
            ".v2e-approved-" + "a" * 31 + ".tmp",
            ".v2e-approved-" + "a" * 32 + ".tmp.keep",
        ):
            (self.state / name).write_bytes(b"keep this file")
        (self.state / (".v2e-approved-" + "c" * 32 + ".tmp")).mkdir()
        linked = self.state / (".v2e-approved-" + "d" * 32 + ".tmp")
        with self.fixture_link(linked, self.mapping):
            before = self.snapshot_state()
            stale = self.state / (".v2e-approved-" + "e" * 32 + ".tmp")
            stale.write_bytes(b"remove this file")
            self.map_text()
            after = self.snapshot_state()
            outputs = {self.html.name, self.pdf.name, self.approved_copy().name}
            self.assertEqual({name: details for name, details in after.items() if name not in outputs}, before)

    def test_fix_h3_failure_before_publish_never_exposes_the_final_copy(self):
        visible_at_fsync = []

        def failed_sync(_fd):
            visible_at_fsync.append(self.approved_copy().exists())
            raise OSError("simulated fsync failure")

        with mock.patch.object(os, "fsync", side_effect=failed_sync):
            self.assert_refuses("simulated fsync failure")
        self.assertEqual(visible_at_fsync, [False])
        self.assertFalse(self.approved_copy().exists())
        self.map_text()
        self.assertEqual(json.loads(self.approved_copy().read_bytes()), self.specification)


@unittest.skipUnless(sys.platform == "darwin", "native macOS source verification")
class SourceApproval(MapFixture, unittest.TestCase):
    def measured_plan(self, protected=()):
        import plan_trees
        draft = plan_trees.build_plan(self.project, [], extra=protected)
        self.write_plan(current_form=True)
        # Fill the generated form with this fixture's two allocated phases.
        measured_tag = re.search(r"<html [^>]*>", draft)[0]
        self.plan.write_text(re.sub(r"<html [^>]*>", lambda _: measured_tag, self.plan.read_text(), count=1))
        self.fingerprint_plan()
        self.write_mapping()
        self.write_ledger(APPROVAL, "DISPOSABLE FIXTURE CONFIRMED")
        return draft

    def test_changed_allocations_before_baseline_and_next_phase(self):
        with mock.patch.object(sys, "path", [str(SCRIPTS)] + sys.path), mock.patch.dict(os.environ, HOME=str(self.home)):
            import planstate
            import render_map
            original = b"flow step\n" * 12 + b"save step\n" * 8
            swapped = b"save step\n" * 8 + b"flow step\n" * 12
            source = self.project / "src/large.py"
            source.write_bytes(original)
            unrelated = self.project / "notes"
            unrelated.write_text("first")
            self.measured_plan()
            unrelated.write_text("other")
            planstate.run(self.project, "check-approval")
            source.write_bytes(swapped)
            with self.assertRaisesRegex(ValueError, r"src/large.py.*Phase 1, src/flow.py.*Phase 2, src/records.py"):
                planstate.run(self.project, "check-approval")
            with self.assertRaisesRegex(ValueError, "show the revised plan"):
                render_map.render_project(self.project)
            # In-progress work can legitimately move a source. Once done, recheck the next phase's rows.
            self.write_ledger(APPROVAL, "DISPOSABLE FIXTURE CONFIRMED", "PHASE 1 STARTED")
            planstate.run(self.project, "check-approval")
            self.write_ledger(APPROVAL, "DISPOSABLE FIXTURE CONFIRMED", "PHASE 1 STARTED", "PHASE 1 COMPLETE")
            with self.assertRaisesRegex(ValueError, r"Phase 2, src/records.py") as changed:
                planstate.run(self.project, "check-approval")
            self.assertNotIn("Phase 1", str(changed.exception))
            # The owner can approve newly measured, updated allocations without undoing Phase 1.
            first_version = self.ledger.read_text()
            self.specification["plan_version"] = "2"
            self.specification["sources"][0]["parts"][0]["to"] = 8
            self.specification["sources"][0]["parts"][1]["from"] = 9
            self.measured_plan()
            self.ledger.write_text(first_version)
            with self.assertRaisesRegex(planstate.Fail, "approval"):
                planstate.run(self.project, "check-approval")
            self.write_ledger("PLAN APPROVED v2", "DISPOSABLE FIXTURE CONFIRMED")
            self.ledger.write_text(first_version + self.ledger.read_text())
            planstate.run(self.project, "check-approval")

    def test_grouped_source_in_phase_from_cell_rechecks_approved_ranges(self):
        with mock.patch.object(sys, "path", [str(SCRIPTS)] + sys.path), mock.patch.dict(os.environ, HOME=str(self.home)):
            import planstate
            import render_map
            from test_plan_measure import forbid_file_opens
            for index in range(100):
                (self.project / "src" / ("kept-%03d" % index)).write_bytes(b"untouched")
            hidden = self.project / "src/season.txt"
            hidden.write_bytes(b"fixture grouped private contents")
            with forbid_file_opens(hidden):
                draft = self.measured_plan(protected=(b"src/season.txt",))
                self.assertIn('class="grouped"><td class="path">src/</td>', draft)
                self.assertNotIn(hashlib.sha256(b"fixture grouped private contents").hexdigest(), draft)
                # In the completed plan the grouped source is named only in a phase's From cell.
                source_cell = '<td class="path">src/large.py</td>'
                plan = self.plan.read_text().replace(source_cell, '<td class="path">src/</td>')
                self.plan.write_text(plan.replace("</article>", "<table><tr><th>From</th>" + source_cell
                                                  + "</tr></table></article>", 1))
                self.fingerprint_plan()
                self.write_mapping()
                self.write_ledger(APPROVAL, "DISPOSABLE FIXTURE CONFIRMED")
                planstate.run(self.project, "check-approval")
                with mock.patch.object(render_map.render_pdf, "print_map", side_effect=MapCommandFixture.fake_pdf), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(render_map.render_project(self.project), 0)
                (self.project / "src/large.py").write_bytes(b"# modified\n" * 20)
                with self.assertRaisesRegex(ValueError, "src/large.py.*Phase 1, src/flow.py"):
                    planstate.run(self.project, "check-approval")

    def test_source_recheck_respects_declared_secret_and_new_alias(self):
        with mock.patch.object(sys, "path", [str(SCRIPTS)] + sys.path), mock.patch.dict(os.environ, HOME=str(self.home)):
            import planstate
            from test_plan_measure import forbid_file_opens
            secret = self.project / "season.txt"
            secret.write_bytes(b"made-up fixture value")
            source = self.project / "src/large.py"
            with forbid_file_opens(secret):
                draft = self.measured_plan(protected=(b"season.txt",))
                self.assertNotIn(hashlib.sha256(b"made-up fixture value").hexdigest(), draft)
                planstate.run(self.project, "check-approval")
                source.unlink()
                os.link(secret, source)
                with self.assertRaisesRegex(ValueError, "src/flow.py"):
                    planstate.run(self.project, "check-approval")


if __name__ == "__main__":
    unittest.main()
