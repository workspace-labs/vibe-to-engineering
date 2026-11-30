"""Portable checks for the numbers the owner sees before approving the plan."""
import json
from html import unescape
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

from support import ROOT

SCRIPTS = ROOT / "skills/vibe-to-engineering/scripts"
with patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
    from checkpoint import Found
    from migration_measure import FileMeasure
    import plan_changes
    from plan_changes import PlanError, parse_changes
    from plan_trees import render_plan
    from private_names import NameMap
    from render_map import PlanEntries, validate_map


def generate(measured, data, names=None, excluded=None):
    ignored, nested = excluded or ([], [])
    found = Found(list(measured), ignored, nested, None)
    changes = parse_changes(data, Path("."), names)
    return render_plan(found, changes, False, names, measured=measured)


def visible(cell):
    return unescape(re.sub("<[^>]+>", "", cell))


def table(page, section, gate="<tbody>", markup=False):
    block = page.split('id="' + section + '"', 1)[1].split(gate, 1)[1].split("</tbody>", 1)[0]
    rows = []
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', block, re.S):
        cells = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)
        rows.append(cells if markup else [visible(cell) for cell in cells])
    return rows


class PlanLines(unittest.TestCase):
    def test_refusals_name_the_change_row(self):
        for row in [
            {"op": "edit", "from": "a"}, {"op": "new", "to": "b"},
            {"op": "split", "from": "a", "to": ["a", "b"]},
            {"op": "split", "from": "a", "to": ["a", "b"], "lines": [1]},
            {"op": "split", "from": "a", "to": ["a", "b"], "lines": [1, 2, 3]},
            {"op": "split", "from": "a", "to": ["a", "b"], "lines": "ab"},
            {"op": "remove", "from": "a", "lines": 1}, {"op": "move", "from": "a", "to": "b", "lines": 2},
        ] + [{"op": "new", "to": "b", "lines": val} for val in
             (-1, True, False, 1.0, "3", None, [], [1], [3, 2], [-1, 3], [True, 3], [0, 1.0], [0, 1, 2], {})]:
            with self.subTest(row=row), self.assertRaisesRegex(PlanError, "row 2"):
                generate({b"a": FileMeasure("text", 4)}, [{"op": "new", "to": "c", "lines": 1}, row])

    def test_duplicate_estimate_identifies_the_row(self):
        rows = json.loads('[{"op":"remove","from":"y"},{"op":"edit","from":"x","lines":1,"lines":2}]',
                          object_pairs_hook=plan_changes.unique_fields)
        with self.assertRaisesRegex(PlanError, "row 2: a change repeats a JSON field"):
            parse_changes(rows, Path("."))

    def test_file_rows_folder_rows_and_cover_reconcile(self):
        sizes = {b"root": 1, b"src/go": 5, b"src/stay": 8, b"src-old/last": 4, b"src/d/edit": 3,
                 b"src/d/split": 6, b"src/d/kept": 5}
        changes = [
            {"op": "move", "from": "src/go", "to": "app/go"},
            {"op": "remove", "from": "src-old/last"},
            {"op": "edit", "from": "src/d/edit", "lines": 0},
            {"op": "split", "from": "src/d/split", "to": ["lib/a", "lib/b"], "lines": [1, [1, 4]]},
            {"op": "split", "from": "src/d/kept", "to": ["src/d/kept", "lib/c"], "lines": [[2, 5], [4, 4]]},
            {"op": "new", "to": "src/new", "lines": [1, 7]},
        ]
        page = generate({k: FileMeasure("text", v) for k, v in sizes.items()}, changes,
                        excluded=([b"cache/a"], [b"vendor/"]))
        folder_rows = table(page, "folder-lines")
        folders = {row[0]: row[1:] for row in folder_rows}
        self.assertEqual(list(folders), [". (root)", "app/", "lib/", "src-old/", "src/", "src/d/", "Project total"])
        self.assertEqual(folders[". (root)"], ["1 → 1", "1 → 1", "32 → 23–35", "-9 to +3", "uncertain"])
        self.assertEqual(folders["src-old/"], ["1 → 0", "4 → 0", "4 → 0", "-4", "removed"])
        self.assertEqual(folders["app/"], ["0 → 1", "0 → 5", "0 → 5", "+5", "new"])
        self.assertEqual(folders["src/d/"], ["3 → 2", "14 → 2–5", "14 → 2–5", "-12 to -9", "shrank"])
        self.assertEqual(folders["Project total"], ["7 → 9", "32 → 23–35", "32 → 23–35", "-9 to +3", "uncertain"])
        self.assertEqual(table(page, "summary"),
                         [["Before (measured)", "7", "32", "src/stay (8 lines)"],
                          ["After (estimated)", "9", "23–35", "src/stay (8 lines)"]])
        files = {row[0]: row[2:4] for row in table(page, "files")}
        self.assertEqual(files, {"root": ["1", "1"], "src/go": ["5", "—"], "app/go": ["—", "5"],
                                 "src/stay": ["8", "8"], "src-old/last": ["4", "—"], "src/d/edit": ["3", "0"],
                                 "src/d/kept": ["5", "2–5"], "src/d/split": ["6", "—"], "lib/a": ["—", "1"],
                                 "lib/b": ["—", "1–4"], "lib/c": ["—", "4"], "src/new": ["—", "1–7"],
                                 "cache/": ["—", "—"], "vendor/": ["—", "—"]})

    def test_range_edges_regenerate_direction_and_possible_largest(self):
        measured = {b"x": FileMeasure("text", 3), b"y": FileMeasure("text", 5)}
        def summary(estimate):
            page = generate(measured, [{"op": "edit", "from": "x", "lines": estimate}])
            return table(page, "folder-lines")[-1][-1], table(page, "summary")[1][-1]
        self.assertEqual(summary([3, 9]), ("uncertain", "Uncertain — x, y (5–9 lines)"))
        self.assertEqual(summary([5, 5]), ("grew", "Tie — x, y (5 lines)"))
        self.assertEqual(summary([0, 3]), ("uncertain", "y (5 lines)"))
        self.assertEqual(summary([2, 4]), ("uncertain", "y (5 lines)"))
        self.assertEqual(summary(1), ("shrank", "y (5 lines)"))
        self.assertEqual(summary(3), ("same", "y (5 lines)"))

    def test_no_counts_for_binary_secret_or_link_destinations(self):
        measured = {b"p": FileMeasure("binary", 0), b"link": FileMeasure("symbolic link", 0),
                    b"alias": FileMeasure("secret file", 0), b"m": FileMeasure("text", 3)}
        changes = [{"op": "new", "to": "asset", "lines": "binary"},
                   {"op": "edit", "from": "link", "lines": "symbolic link"},
                   {"op": "split", "from": "alias", "to": ["alias", ".env"], "lines": ["secret file", "secret file"]},
                   {"op": "move", "from": "m", "to": "private.pem"}]
        page = generate(measured, changes)
        rows = {r[0]: r[2:4] for r in table(page, "files")}
        self.assertEqual(rows["p"], ["binary", "binary"])
        self.assertEqual(rows["link"], ["symbolic link", "symbolic link"])
        self.assertEqual(rows["private.pem"], ["—", "secret file"])
        self.assertEqual(rows[".env"], ["—", "secret file"])
        self.assertEqual(rows["alias"], ["secret file", "secret file"])
        self.assertEqual(rows["asset"], ["—", "binary"])
        self.assertEqual(table(page, "summary")[1], ["After (estimated)", "6", "0", "No counted text files"])
        for row in ({"op": "edit", "from": name, "lines": 99} for name in ("link", "alias", "p")):
            with self.subTest(row=row), self.assertRaisesRegex(PlanError, "row 1"):
                generate(measured, [row])
        for name, value in ((".env", 3), (".env", "binary"), ("new", "secret file")):
            with self.subTest(name=name, value=value), self.assertRaisesRegex(PlanError, "row 1"):
                generate(measured, [{"op": "new", "to": name, "lines": value}])

    def test_grouped_nontext_kinds_and_name_map_escaping(self):
        measured = {("Private/<&>/%03d" % i).encode(): FileMeasure("text", 1) for i in range(99)}
        measured[b"Private/<&>/picture"] = FileMeasure("binary", 0)
        page = generate(measured, [])
        self.assertIn("99 (1 binary)", page)
        self.assertIn("Private/&lt;&amp;&gt;/", page)
        measured = {b"Unlisted/<&>/many": FileMeasure("text", 8)}
        page = generate(measured, [], NameMap({"Unlisted": "private-label-x"}))
        self.assertNotIn("Unlisted", page)
        self.assertEqual(table(page, "folder-lines")[2][0], "private-label-x/<&>/")
        largest = table(page, "summary", markup=True)[0][-1]
        self.assertIn("private-label-x/&lt;&amp;&gt;/many", largest)
        self.assertEqual(visible(largest), "private-label-x/<&>/many (8 lines)")

    def test_new_plan_grouped_files_ranges_and_moves_are_readable_by_the_map(self):
        measured = {("Keep/item%03d" % i).encode(): FileMeasure("text", 1) for i in range(100)}
        measured.update({b"old": FileMeasure("text", 2), b"asset": FileMeasure("binary", 0)})
        changes = [{"op": "move", "from": "old", "to": "next"},
                   {"op": "new", "to": "added", "lines": [2, 5]}]
        page = generate(measured, changes)
        page = re.sub(r"<!-- optional allocation row -->.*?<!-- /optional allocation row -->", "", page, flags=re.S)
        evidence = {"PLAN_VERSION": "1", "PHASE_NUMBER": "1", "PHASE_TITLE": "Create module",
                    "NEW_FILE_OLD_LINES_2": "none", "NEW_FILE_PHASE_2": "1",
                    "NEW_FILE_EVIDENCE_STATE_2": "exact"}
        for key, value in evidence.items():
            page = page.replace("{{" + key + "}}", value)
        entries = PlanEntries(page)
        self.assertTrue({"Keep/", "asset", "old", "next", "added"} <= entries.paths)
        self.assertEqual(entries.allocations, {"added": (1, 2, 5)})
        mapping = {"schema": 1, "project": "Example", "plan_version": "1", "sources": [], "phases": [
            {"number": 1, "title": "Create module", "files": [
                {"path": "added", "lines_low": 2, "lines_high": 5, "from": []}]}]}
        validate_map(mapping, entries)

    def test_allocations_carry_the_same_sizes_and_regenerate_from_one_input(self):
        measured = {b"main": FileMeasure("text", 8), b"edit": FileMeasure("text", 3),
                    b"move": FileMeasure("text", 2)}
        changes = [{"op": "split", "from": "main", "to": ["main", "part"], "lines": [1, [2, 4]]},
                   {"op": "edit", "from": "edit", "lines": 6},
                   {"op": "move", "from": "move", "to": "moved"}, {"op": "new", "to": "image", "lines": "binary"}]
        def checked_page():
            page = generate(measured, changes)
            self.assertNotIn("{{NEW_FILE_LINES", page)
            self.assertEqual(page.count("<!-- optional allocation row -->"), 2)
            for index in range(1, 5):
                page = page.replace("{{NEW_FILE_PHASE_%d}}" % index, "1")
                page = page.replace("{{NEW_FILE_EVIDENCE_STATE_%d}}" % index, "exact")
            self.assertIn('image</td><td>binary</td><td>{{NEW_FILE_WHY_5}}', page)
            reason = table(page, "new-files", markup=True)[0][3]
            self.assertEqual(visible(reason.split("<br>", 1)[0]), "Phase 1 / 1 line")
            return PlanEntries(page).allocations
        expected = {"main": (1, 1, 1), "part": (1, 2, 4), "edit": (1, 6, 6), "moved": (1, 2, 2)}
        self.assertEqual(checked_page(), expected)
        changes[0]["lines"][1] = [5, 5]
        expected["part"] = (1, 5, 5)
        self.assertEqual(checked_page(), expected)

    def test_folder_order_matches_the_full_tree_including_case_and_prefixes(self):
        measured = {path: FileMeasure("text", 0) for path in
                    (b"z/a", b"SRC-old/file", b"src/a", b"src/Z/b", b"src/a-2/c", b"src/a_b/d")}
        page = generate(measured, [])
        folders = [row[0] for row in table(page, "folder-lines")][1:-1]
        self.assertEqual(folders, ["SRC-old/", "src/", "src/a-2/", "src/a_b/", "src/Z/", "z/"])
        tree = page.split('id="full-tree-before"', 1)[1].split("</section>", 1)[0]
        indices = [tree.index(path.rstrip("/").split("/")[-1] + "/") for path in folders]
        self.assertEqual(indices, sorted(indices))

    def test_large_numbers_across_the_plan_and_approved_map_forms(self):
        measured = {("copies/%04d" % i).encode(): FileMeasure("text", 1) for i in range(1000)}
        measured[b"main.py"] = FileMeasure("text", 2000)
        changes = [{"op": "edit", "from": "main.py", "lines": [2001, 2005]},
                   {"op": "new", "to": "notes.txt", "lines": 1000}]
        page = generate(measured, changes)
        self.assertEqual(table(page, "summary")[0][1:], ["1,001", "3,000", "main.py (2,000 lines)"])
        self.assertEqual(table(page, "summary")[1][1:], ["1,002", "4,001–4,005", "main.py (2,001–2,005 lines)"])
        rows = {row[0]: row[1:4] for row in table(page, "files")}
        self.assertEqual(rows["copies/"], ["1,000 files, unchanged", "1,000", "1,000"])
        self.assertEqual(rows["main.py"], ["~ edited", "2,000", "2,001–2,005"])
        folders = {row[0]: row[1:] for row in table(page, "folder-lines")}
        self.assertEqual(folders["Project total"],
                         ["1,001 → 1,002", "3,000 → 4,001–4,005", "3,000 → 4,001–4,005",
                          "+1,001 to +1,005", "grew"])
        self.assertIn("1,001 files saved", page)
        headings = [visible(row[3].split("<br>", 1)[0]) for row in table(page, "new-files", markup=True)]
        self.assertEqual(headings, ["Phase {{NEW_FILE_PHASE_1}} / 2,001–2,005 lines",
                                    "Phase {{NEW_FILE_PHASE_2}} / 1,000 lines"])
        for index in (1, 2):
            page = page.replace("{{NEW_FILE_PHASE_%d}}" % index, "1")
            page = page.replace("{{NEW_FILE_EVIDENCE_STATE_%d}}" % index, "exact")
            page = page.replace("{{NEW_FILE_OLD_LINES_%d}}" % index, "none")
        for field, value in (("PLAN_VERSION", "1"), ("PHASE_NUMBER", "1"), ("PHASE_TITLE", "Update files")):
            page = page.replace("{{" + field + "}}", value)
        mapping = {"schema": 1, "project": "Example", "plan_version": "1", "sources": [],
                   "phases": [{"number": 1, "title": "Update files", "files": [
                       {"path": "main.py", "lines_low": 2001, "lines_high": 2005, "from": []},
                       {"path": "notes.txt", "lines_low": 1000, "lines_high": 1000, "from": []}]}]}
        expected = {"main.py": (1, 2001, 2005), "notes.txt": (1, 1000, 1000)}
        # Both earlier forms wrote plain text inside the allocation heading. The
        # unmarked form expressed exact values with a repeated pair of endpoints.
        headings = ("<b>Phase 1 / 2001-2005 lines</b>", "<b>Phase 1 / 1000 lines</b>")
        self.assertEqual(len(re.findall(r"<b>Phase 1 / .*?</b>", page)), len(headings))
        old_headings = iter(headings)
        older = re.sub(r"<b>Phase 1 / .*?</b>", lambda _: next(old_headings), page)
        marked = older.replace("v2e-plan-3", "v2e-plan-2")
        unmarked = older.replace(' class="v2e-plan-3"', "").replace(" / 1000 lines</b>", " / 1000–1000 lines</b>")
        for form in (page, marked, unmarked):
            entries = PlanEntries(form)
            self.assertEqual(entries.allocations, expected)
            validate_map(mapping, entries)
        malformed = page.replace("1,000", "1,00")
        self.assertNotIn("notes.txt", PlanEntries(malformed).allocations)

    def test_folder_guide_explains_which_rows_add_up_and_why_direction_can_vary(self):
        guide = generate({}, []).split('id="folder-lines">', 1)[1].split("<table>", 1)[0]
        for phrase in ("each file counts once", "a file can appear in several folder totals",
                       "may grow, shrink or stay the same", "lowest estimates", "highest estimates",
                       "Binary files, secret files and symbolic links", "Ignored files, nested repositories",
                       "up to two"):
            self.assertIn(phrase, guide)

    def test_empty_inventory_has_root_and_total(self):
        page = generate({}, [])
        self.assertEqual([row[0] for row in table(page, "folder-lines")], [". (root)", "Project total"])
        self.assertEqual(table(page, "summary")[0][1:], ["0", "0", "No counted text files"])

    def test_folder_statuses_and_numeric_groups_have_only_the_allowed_breaks(self):
        before = {"steady/a": 3, "growing/a": 1, "shrinking/a": 3, "retired/a": 1,
                  "wide-name-for-the-variable-estimate/a": 2345678}
        changes = [{"op": "edit", "from": "growing/a", "lines": 2},
                   {"op": "edit", "from": "shrinking/a", "lines": 2},
                   {"op": "remove", "from": "retired/a"}, {"op": "new", "to": "added/a", "lines": 1},
                   {"op": "edit", "from": "wide-name-for-the-variable-estimate/a", "lines": [1234567, 3456789]}]
        page = generate({p.encode(): FileMeasure("text", n) for p, n in before.items()}, changes)
        rows = table(page, "folder-lines", markup=True)
        css = page.split("<style>")[1].split("</style>")[0]
        with self.subTest(element="status badge"):
            self.assertRegex(css, r"\.badge\s*\{[^}]*white-space:\s*nowrap")
            self.assertNotRegex(css, r"#folder-lines\s+\.badge\s*\{[^}]*white-space:\s*normal")
        statuses = set()
        for folder, files, direct, inclusive, change, badge in rows:
            with self.subTest(folder=folder):
                status = visible(badge)
                statuses.add(status)
                self.assertEqual(badge, '<span class="badge %s">%s</span>' % (status, status))
                for cell in (files, direct, inclusive, change):
                    value = visible(cell)
                    groups = re.split(r"(?<= →) |(?<= to) ", value)
                    self.assertEqual(cell, " ".join('<span class="line-part">%s</span>' % group for group in groups))
        self.assertEqual(statuses, {"new", "removed", "grew", "shrank", "same", "uncertain"})
        variable = next(row for row in rows if row[0] == "wide-name-for-the-variable-estimate/")
        self.assertEqual(visible(variable[2]), "2,345,678 → 1,234,567–3,456,789")
        self.assertEqual(visible(variable[4]), "-1,111,111 to +1,111,111")
        self.assertRegex(css, r"\.line-part\b[^{}]*\{[^}]*white-space:\s*nowrap")

    def test_wide_file_cover_and_allocation_values_are_protected(self):
        page = generate({b"main": FileMeasure("text", 1234567)},
                        [{"op": "edit", "from": "main", "lines": [1234567, 2345678]}])
        bounds = "1,234,567–2,345,678"
        for count, row in zip(("1,234,567", bounds), table(page, "summary", markup=True)):
            self.assertEqual(row[2], count)
            self.assertIn('<span class="line-part">%s</span>' % count, row[3])
        file_row, = table(page, "files", markup=True)
        self.assertEqual(file_row[2:4], ["1,234,567", bounds])
        allocation, = table(page, "new-files", markup=True)
        self.assertIn('<span class="line-part">%s</span>' % bounds, allocation[3])
        # A bare number uses its enclosing numeric cell as the no-break element.
        for section, labels in (("summary", ("1,234,567", bounds)), ("files", ("1,234,567", bounds))):
            block = page.split('id="' + section + '"', 1)[1].split("</tbody>", 1)[0]
            for label in labels:
                self.assertIn('<td class="num">%s</td>' % label, block)
        css = page.split("<style>")[1].split("</style>")[0]
        for selector in (".totals td.num", "#files td.num"):
            self.assertRegex(css, re.escape(selector) + r"[^{}]*\{[^}]*white-space:\s*nowrap")
