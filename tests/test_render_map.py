"""Map presentation, publication and native printing on disposable projects."""
import base64
import contextlib
from html import escape
import io
import hashlib
import os
import re
import subprocess
import sys
import unittest
from unittest import mock
from xml.etree import ElementTree

from map_fixture import APPROVAL, MapCommandFixture, MapFixture, PDF_FIXTURE, SCRIPT
from map_update_cases import MapUpdateCases


class MapPortable(MapUpdateCases, MapCommandFixture, unittest.TestCase):
    def test_ledger_waiting_now_failed_and_done(self):
        events = [APPROVAL]
        for event, expected in ((None, "Waiting"), ("PHASE 1 STARTED", "Now"),
                                ("PHASE 1 FAILED", "Failed"), ("PHASE 1 COMPLETE", "Done")):
            with self.subTest(expected=expected):
                if event:
                    events.append(event)
                self.write_ledger(*events)
                self.assert_states(self.map_text(), expected, "Waiting")

    def test_phase_restore_keeps_earlier_phases_and_allows_retry(self):
        self.seed_approved_copy()
        events = [APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 STARTED", "PHASE 2 FAILED"]
        for checkpoint in ("01-phase-1", "r2-01-phase-1"):
            with self.subTest(checkpoint=checkpoint):
                restore = "RESTORED " + checkpoint
                self.write_ledger(*events, restore)
                self.assert_states(self.map_text(), "Done", "Waiting")
                self.write_ledger(*events, restore, "PHASE 2 STARTED")
                self.assert_states(self.map_text(), "Done", "Now")
                self.write_ledger(*events, restore, "PHASE 2 STARTED", "PHASE 2 COMPLETE")
                self.assert_states(self.map_text(), "Done", "Done")

    def test_baseline_restore_puts_every_phase_back_to_waiting(self):
        for checkpoint in ("00-baseline", "00-baseline-checked"):
            with self.subTest(checkpoint=checkpoint):
                self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 FAILED", "RESTORED " + checkpoint)
                text = self.map_text()
                self.assert_states(text, "Waiting", "Waiting")
                self.assertIn("Phase 1 retry approval", text)

    def test_unrecognized_restore_is_refused(self):
        self.write_ledger(APPROVAL, "RESTORED pre-restore-example")
        self.assert_refuses("restore", "checkpoint")

    def test_migration_stop_is_visible_and_does_not_erase_phase_state(self):
        self.seed_approved_copy()
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 FAILED", "MIGRATION STOPPED")
        text = self.map_text()
        self.assertRegex(text, r">[^<>]*\bStopped\b[^<>]*<")
        self.assert_states(text, "Done", "Failed")

    def test_completed_phase_displays_actual_lines_with_planned_range(self):
        self.seed_approved_copy()
        (self.project / "src" / "flow.py").write_bytes(b"first\r\nsecond\nthird")
        (self.project / "src" / "records.py").write_bytes(b"four\nfive\n")
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 STARTED")
        text = self.map_text()
        self.assertRegex(self.phase_card(text, 1), r"10\s*[–—-]\s*15")
        self.assertRegex(self.phase_card(text, 1), r"Actual:\s*3\b")
        self.assertNotIn("Actual:", self.phase_card(text, 2))

    def test_current_form_map_uses_plan_line_rule_before_and_after_a_phase(self):
        large = self.project / "src" / "large.py"
        large.write_bytes(("example\r\n" * 20).encode("utf-16"))
        # The archived form still uses its original byte-based count.
        self.assert_refuses("source line count differs")
        self.write_plan(current_form=True)
        self.write_mapping()
        self.write_ledger(APPROVAL)
        # Native disk admission is covered by SourceApproval. This fixture also runs on Windows.
        identities = {"src/large.py": (20, hashlib.sha256(large.read_bytes()).hexdigest())}
        checker = mock.patch("plan_entries.current_source_identities", return_value=identities)
        checker.start()
        self.addCleanup(checker.stop)
        self.assert_states(self.map_text(), "Waiting", "Waiting")

        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE")
        output = self.project / "src" / "flow.py"
        for data, expected in (("a\r\nb\r\n".encode("utf-32"), "2"), (b"a\rb", "2"),
                               ("a\nb\n".encode("utf-16"), "2"), (b"", "0"), (b"\x00", "binary")):
            with self.subTest(data=data):
                output.write_bytes(data)
                self.assertIn("Actual: " + expected, self.phase_card(self.map_text(), 1))
        with mock.patch.object(self.renderer, "project_file") as opener:
            self.assertEqual(self.renderer.actual_lines(self.project, "ignored.key", True), "secret file")
            opener.assert_not_called()

    def test_approved_characterization_check_in_state_folder_can_be_mapped(self):
        path = ".vibe-to-engineering/checks/check_cli.py"
        file = self.specification["phases"][0]["files"][0]
        file["path"] = path
        self.write_plan()
        self.write_mapping()
        self.seed_approved_copy()
        planned = self.project / path
        planned.parent.mkdir()
        planned.write_text("# first\n# second\n", encoding="utf-8")
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE")
        card = self.phase_card(self.map_text(), 1).replace("<br>", "")
        self.assertIn(path, card)
        self.assertIn("Actual: 2", card)

    def test_completed_missing_linked_and_nonregular_files_are_missing(self):
        self.seed_approved_copy()
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE", "PHASE 2 COMPLETE")
        (self.project / "src" / "flow.py").mkdir()
        self.assertEqual(self.map_text().count("Actual: missing"), 2)
        outside = self.base / "outside.py"
        outside.write_bytes(b"outside\n" * 148)
        with self.fixture_link(self.project / "src" / "records.py", outside):
            text = self.map_text()
        self.assertEqual(text.count("Actual: missing"), 2)
        self.assertNotIn("Actual: 148", text)

    def test_user_labels_are_escaped_text(self):
        hostile = '<img src="https://example.invalid/fixture.png" onerror="oops()"> & quoted'
        short_hostile_label = "<script>x</script>"
        self.specification["project"] = hostile
        self.specification["sources"][0]["parts"][0]["label"] = short_hostile_label
        self.specification["phases"][0]["title"] = hostile
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()
        text = self.map_text()
        self.assertNotIn(hostile, text)
        self.assertGreaterEqual(text.replace("<br>", "").count(escape(hostile)), 2)
        self.assertNotIn(short_hostile_label, text)
        self.assertIn(f"<b>{escape(short_hostile_label)}</b>", text)
        self.assertEqual(self.renderer.render_pdf.static_problems(text), [])

    def test_hostile_theme_markup_is_refused_before_pdf_rendering(self):
        theme = self.home / ".vibe-to-engineering" / "map-theme.css"
        theme.parent.mkdir()
        theme.write_text('</style><img src="https://example.invalid/fixture.png">', encoding="utf-8")
        self.assert_refuses("theme", saves_approval=True)

    def test_theme_css_must_pass_the_existing_pdf_checks(self):
        theme = self.home / ".vibe-to-engineering" / "map-theme.css"
        theme.parent.mkdir()
        theme.write_text('@import "https://example.invalid/theme.css";', encoding="utf-8")
        self.seed_approved_copy()
        before = self.snapshot_state()
        real_pdf = self.renderer.render_pdf.print_map
        with mock.patch.object(self.renderer.render_pdf, "require_supported_platform"), \
                mock.patch.object(self.renderer.render_pdf, "find_browser") as browser:
            code, output, _ = self.run_map(renderer=real_pdf)
        self.assertNotEqual(code, 0, output)
        self.assertEqual(self.snapshot_state(), before)
        browser.assert_not_called()

    def test_map_reports_browser_signals_in_public_and_confidential_mode(self):
        self.seed_approved_copy()
        self.html.write_bytes(b"previous HTML")
        self.pdf.write_bytes(PDF_FIXTURE)
        before = self.snapshot_state()
        name_map = self.base / "names.json"
        name_map.write_text('{"private browser log":"private-log"}', encoding="utf-8")
        for status in (-9, 9):
            for confidential in (False, True):
                args = [str(SCRIPT), "--project", str(self.project)]
                if confidential:
                    args += ["--name-map", str(name_map)]
                output = io.StringIO()
                with self.subTest(status=status, confidential=confidential), \
                        mock.patch.object(self.renderer, "require_supported_platform"), \
                        mock.patch.object(self.renderer.render_pdf, "require_supported_platform"), \
                        mock.patch.object(self.renderer.render_pdf, "find_browser", return_value="/fixture/browser"), \
                        mock.patch.object(self.renderer.render_pdf, "subprocess", wraps=subprocess) as browser, \
                        contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    browser.run.return_value = subprocess.CompletedProcess([], status, b"", b"private browser log")
                    self.assertEqual(self.renderer.main(args), 1, output.getvalue())
                    browser.run.assert_called_once()
                    self.assertEqual(self.snapshot_state(), before)
                    self.assertEqual("private browser log" in output.getvalue(), not confidential)
                    self.assertEqual(output.getvalue().count("Chrome may be blocked by a sandbox."), int(status < 0))

    def test_pdf_failure_preserves_both_previous_outputs(self):
        self.seed_approved_copy()
        self.html.write_bytes(b"previous HTML")
        self.pdf.write_bytes(PDF_FIXTURE)
        before = self.snapshot_state()
        code, output, render = self.run_map(renderer=lambda argv: 1)
        self.assertNotEqual(code, 0, output)
        render.assert_called_once()
        self.assertEqual(self.snapshot_state(), before)

    def test_many_small_source_parts_do_not_add_pages(self):
        source = self.specification["sources"][0]
        source["lines"] = 100
        source["parts"] = [{"id": "flow", "label": "Flow", "from": 1, "to": 67}] + [
            {"id": f"part-{line}", "label": f"Slice {line}", "from": line, "to": line}
            for line in range(68, 101)
        ]
        (self.project / source["path"]).write_bytes(b"# original\n" * 100)
        first, second = self.specification["phases"]
        first["files"][0]["from"] = [{"part": p["id"], "exact": True} for p in source["parts"][:17]]
        second["files"][0]["from"] = [{"part": p["id"], "exact": True} for p in source["parts"][17:]]
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        text = self.map_text()
        self.assertEqual(len(re.findall(r'<section class="sheet\b', text)), 1)
        self.assertEqual(text.count('class="segment '), 34)
        self.assertEqual(text.count('class="source-label '), 1)
        self.assertIn("<b>Flow</b>", text)
        payload = re.search(r'data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)', text)[1]
        paths = ElementTree.fromstring(base64.b64decode(payload, validate=True))
        self.assertEqual(len(paths), 34)
        # File positions are relative to the inside of the card's one-pixel border.
        for number, links in ((1, paths[:17]), (2, paths[17:])):
            card_top = int(re.search(r'id="phase-%d"[^>]+top:(\d+)px' % number, text)[1])
            row = re.search(r'class="file"[^>]+top:(\d+)px;height:(\d+)px', self.phase_card(text, number))
            row_center = card_top + 1 + int(row[1]) + int(row[2]) / 2
            self.assertTrue(all(float(path.attrib["d"].rsplit(" ", 1)[-1]) == row_center for path in links))

    def test_file_rows_display_their_linked_ranges_and_exactness(self):
        first, second = self.specification["phases"]
        first["files"][0]["from"].append({"part": "record", "exact": False})
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        text = self.map_text()
        self.assertIn('class="file-evidence">1–12, part of 13–20<', self.phase_card(text, first["number"]))
        self.assertIn('class="file-evidence">part of 13–20<', self.phase_card(text, second["number"]))

    def test_many_source_headings_leave_room_for_positive_bar_segments(self):
        phase = self.specification["phases"][0]
        phase["files"] = []
        self.specification.update(sources=[], phases=[phase])
        for index in range(20):
            path = f"src/original/substantial-component/source-{index:02d}.py"
            part = f"part-{index}"
            count = 10 + index
            self.specification["sources"].append({"path": path, "lines": count, "parts": [
                {"id": part, "label": "Whole file", "from": 1, "to": count},
            ]})
            parent = self.project / path
            parent.parent.mkdir(parents=True, exist_ok=True)
            parent.write_bytes(b"# original\n" * count)
            phase["files"].append({"path": f"src/target-{index:02d}.py", "lines_low": count, "lines_high": count,
                                   "from": [{"part": part, "exact": True}]})
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        text = self.map_text()
        self.assertIn("Page 1 of 1", text)
        self.assertNotIn("@page extended-", text)
        self.assertEqual(text.count('class="source-range" title='), 20)
        heights = re.findall(r'class="segment [^"]+" style="[^"]+height:([-\d.]+)px', text)
        self.assertEqual(len(heights), 20)
        self.assertTrue(all(float(height) > 0 for height in heights))

    def test_filenames_stay_whole_and_shared_folders_appear_once_per_phase(self):
        first = self.specification["phases"][0]
        name = "AnUnbrokenFileNameThatNeedsTheFullWidthOfTheRow.tsx"
        first["files"][0]["path"] = "src/shared-folder/" + name
        first["files"].append(dict(first["files"][0], path="src/shared-folder/Second.tsx"))
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        card = self.phase_card(self.map_text(), 1)
        self.assertIn(f">{name}</", card)
        self.assertIn(">Second.tsx</", card)
        self.assertEqual(card.count(">src/shared-folder/</"), 1)

    def test_mixed_folders_are_shown_on_their_rows_and_wrap_after_slashes(self):
        first = self.specification["phases"][0]
        parent = "src/specific-eligibility/assessment-implementation/external-result/"
        first["files"][0]["path"] = parent + "First.tsx"
        first["files"].append(dict(first["files"][0], path="packages/reader/Second.tsx"))
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        card = self.phase_card(self.map_text(), 1)
        folders = re.findall(r'class="file-folder">(.*?)</', card)
        self.assertEqual([folder.replace("<br>", "") for folder in folders], [parent, "packages/reader/"])
        self.assertIn("/<br>", folders[0])
        self.assertEqual(folders[0].count("<br>"), folders[0].count("/<br>"))
        self.assertIn(">First.tsx</", card)
        self.assertIn(">Second.tsx</", card)

    def test_equal_estimates_and_line_counts_use_compact_number_format(self):
        source = self.specification["sources"][0]
        source["lines"] = source["parts"][1]["to"] = 3691
        (self.project / source["path"]).write_bytes(b"# original\n" * 3691)
        first, second = self.specification["phases"]
        first["files"][0].update(lines_low=1381, lines_high=1381)
        second["files"][0].update(lines_low=1240, lines_high=1600)
        self.write_plan()
        self.write_ledger(APPROVAL, "PHASE 1 COMPLETE")
        self.write_mapping()
        self.seed_approved_copy()
        (self.project / first["files"][0]["path"]).write_bytes(b"# extracted\n" * 1234)

        text = self.map_text()
        self.assertIn("3,691 lines today", text)
        self.assertIn("~1,381<br>Actual: 1,234", self.phase_card(text, 1))
        self.assertIn("1,240–1,600", self.phase_card(text, 2))

    def test_no_source_page_uses_a_short_message_in_the_source_column(self):
        self.specification["sources"] = []
        for phase in self.specification["phases"]:
            phase["files"][0]["from"] = []
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        text = self.map_text()
        self.assertIn('<p class="source empty">No source ranges.</p>', text)
        self.assertNotIn('class="segment ', text)
        self.assertIn("Page 1 of 1", text)

    def test_long_map_breaks_between_phases_and_keeps_every_file(self):
        for phase in self.specification["phases"]:
            prototype = phase["files"][0]
            phase["files"] = [dict(prototype, path="src/chunk-%d-%02d.py" % (phase["number"], index))
                              for index in range(20)]
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()
        sheets = self.map_text().split("</section>")
        for index, phase in enumerate(self.specification["phases"], 1):
            page = sheets[index - 1]
            self.assertIn("Page %d of 2" % index, page)
            self.assertEqual(page.count('<article id="phase-'), 1)
            for file in phase["files"]:
                self.assertIn(file["path"], page)

    def test_platform_refuses_before_resolving_project(self):
        before = self.snapshot_state()
        with mock.patch.object(self.renderer, "resolve_project") as resolve:
            code, output, pdf = self.run_map(side_effect=self.renderer.PlatformRefusal("macOS only"))
        self.assertNotEqual(code, 0, output)
        self.assertIn("macOS", output)
        self.assertEqual(self.snapshot_state(), before)
        resolve.assert_not_called()
        pdf.assert_not_called()


@unittest.skipUnless(sys.platform == "darwin", "native macOS browser render")
class MapRenderer(MapFixture, unittest.TestCase):
    def test_printed_map_accepts_solid_and_dashed_connector_image(self):
        if not os.environ.get("V2E_BROWSER"):
            if os.environ.get("V2E_REQUIRE_MATRIX"):
                self.fail("native validation requires the pinned V2E_BROWSER")
            self.skipTest("set V2E_BROWSER to a native Chrome-family browser")
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--project", str(self.project)],
                                env=env, capture_output=True, text=True, timeout=195)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        text = self.html.read_text(encoding="utf-8")
        payloads = re.findall(r'<img\b[^>]*\bsrc="data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)"', text)
        self.assertEqual(len(payloads), 1)
        self.assertNotRegex(text, r"(?i)<\s*svg\b")
        layer = ElementTree.fromstring(base64.b64decode(payloads[0], validate=True))
        self.assertEqual(layer.tag, "{http://www.w3.org/2000/svg}svg")
        paths = list(layer)
        self.assertEqual(len(paths), 2)
        self.assertTrue(all(path.tag == "{http://www.w3.org/2000/svg}path" and not list(path) for path in paths))
        self.assertEqual(sum("stroke-dasharray" in path.attrib for path in paths), 1)
        pdf = self.pdf.read_bytes()
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page(?!s)\b", pdf)), 1)

    def test_oversized_phase_continues_on_a4_with_only_page_local_source_parts(self):
        if not os.environ.get("V2E_BROWSER"):
            if os.environ.get("V2E_REQUIRE_MATRIX"):
                self.fail("native validation requires the pinned V2E_BROWSER")
            self.skipTest("set V2E_BROWSER to a native Chrome-family browser")
        first, second = self.specification["phases"]
        prototype = first["files"][0]
        first["files"][0] = dict(prototype, path="src/check.py", **{"from": []})
        second["files"] = [dict(prototype, path=f"src/chunk-{index:02d}.py") for index in range(30)]
        second["files"].append(dict(second["files"][-1], path="src/final.py",
                                    **{"from": [{"part": "record", "exact": False}]}))
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--project", str(self.project)],
                                env=env, capture_output=True, text=True, timeout=195)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        pdf = self.pdf.read_bytes()
        boxes = re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", pdf)
        self.assertEqual(len(boxes), 3)
        self.assertEqual(len(re.findall(rb"/Type\s*/Page(?!s)\b", pdf)), 3)
        for width, height in boxes:
            self.assertAlmostEqual(float(width), 595, delta=1)
            self.assertAlmostEqual(float(height), 842, delta=1)

        first_page, second_page, third_page, _ = self.html.read_text(encoding="utf-8").split("</section>")
        self.assertIn("No source ranges.", first_page)
        self.assertNotIn('class="segment ', first_page)
        self.assertIn("Move records", second_page)
        self.assertIn("Move records", third_page)
        self.assertIn("20 lines today", second_page)
        self.assertIn("20 lines today", third_page)
        self.assertEqual(second_page.count('class="segment '), 1)
        self.assertEqual(third_page.count('class="segment '), 2)
        self.assertNotIn("part of 13–20", second_page)
        self.assertIn("part of 13–20", third_page)
        for file in second["files"]:
            self.assertEqual((second_page + third_page).count(">" + file["path"].split("/")[-1] + "</"), 1)


if __name__ == "__main__":
    unittest.main()
