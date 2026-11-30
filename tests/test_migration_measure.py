"""Portable measurements from synthetic checkpoint file records (all paths and bytes invented)."""
import codecs
from html import unescape
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from gitrun import SYMLINK
from migration_measure import (Counts, FileMeasure, evidence_html, exact_moves, file_measures,
                               folder_measures, measure_text)
from private_names import NameMap
from render_pdf import PLACEHOLDER, SCRIPT, static_problems

FILE = "100644"


class MigrationMeasure(unittest.TestCase):
    def test_line_boundaries(self):
        for data, count in ((b"", 0), (b"one", 1), (b"one\n", 1), (b"one\n\ntwo", 3),
                            (b"\r\n\r\n", 2), (b"one\r\ntwo\r\n", 2), (b"one\rtwo", 2),
                            (b"\n\r", 2), (codecs.BOM_UTF8, 0), ("one\r\ntwo".encode("utf-16"), 2),
                            ("lines\n".encode("utf-32"), 1)):
            with self.subTest(data=data):
                self.assertEqual(measure_text(data), FileMeasure("text", count))

    def test_malformed_unicode_and_nontext_control_bytes(self):
        for data in (codecs.BOM_UTF32_LE + b"\0", codecs.BOM_UTF16_BE + b"\xd8\0",
                     codecs.BOM_UTF8 + b"\xff", b"bin\x7f", "bin\u0080".encode("utf-8")):
            self.assertEqual(measure_text(data), FileMeasure("binary", 0))

    def test_binary_and_links_are_files_without_measured_lines(self):
        blobs = {"a": b"one\0\ntwo", "b": b"\xff\n", "c": b"abc\x01\n", "d": b"",
                 "e": b"plain text with two\nlines\n"}
        tree = {key.encode(): (FILE, key) for key in blobs}
        tree[b"link"] = (SYMLINK, "never follow")
        read = Mock(side_effect=blobs.__getitem__)
        old, new = file_measures({}, tree, read)
        self.assertEqual(old, {})
        self.assertEqual([new[k].kind for k in (b"a", b"b", b"c", b"link")],
                         ["binary", "binary", "binary", "symbolic link"])
        self.assertEqual(folder_measures(new)[1], Counts(6, 2))
        self.assertEqual(read.call_count, 5)

    def test_no_protected_blob_requested_even_under_ordinary_alias_in_opposite_tree(self):
        before = {b"safe/a": (FILE, "old"), b"old/ID_ED25519.PUB": (FILE, "protected-at-baseline"),
                  b"lib/plain.txt": (FILE, "protected-at-final"), b"plain": (FILE, "old")}
        after = {b"safe/a": (FILE, "old"), b"new/.ENV.local": (FILE, "protected-at-final"),
                 b"exported.txt": (FILE, "protected-at-baseline")}
        def read_ordinary(oid):
            self.assertEqual(oid, "old", "measurement requested a protected blob")
            return b"x\n"
        read = Mock(side_effect=read_ordinary)
        old, new = file_measures(before, after, read)
        read.assert_called_once_with("old")
        for entry in (old[b"old/ID_ED25519.PUB"], old[b"lib/plain.txt"],
                      new[b"new/.ENV.local"], new[b"exported.txt"]):
            self.assertEqual(entry, FileMeasure("not read", 0))

    def test_move_requires_unique_identical_content_with_same_file_kind(self):
        before = {b"depart": (FILE, "one"), b"dup": (FILE, "dup"), b"keep": (FILE, "dup"),
                  b"old": (FILE, "old bytes"), b"link": (SYMLINK, "link target"),
                  b"single": (FILE, "many"), b"keep.txt": (FILE, "common")}
        after = {b"arrive": ("100755", "one"), b"copy": (FILE, "dup"), b"keep": (FILE, "dup"),
                 b"similar": (FILE, "new bytes"), b"file": (FILE, "link target"),
                 b"first": (FILE, "many"), b"second": (FILE, "many"), b"keep.txt": (FILE, "common")}
        self.assertEqual(exact_moves(before, after), {b"arrive": b"depart"})

    def test_statuses_count_direct_files_once_even_with_intermediate_folders(self):
        before = {b"root": (FILE, "one"), b"src/a.txt": (FILE, "two"), b"src/deep/leaf": (FILE, "one"),
                  b"keep.txt": (FILE, "one"), b"gone/leaf": (FILE, "one")}
        after = {b"root": (FILE, "three"), b"src/a.txt": (FILE, "empty"), b"src/deep/leaf": (FILE, "one"),
                 b"keep.txt": (FILE, "one"), b"new/sub/leaf": (FILE, "empty")}
        blobs = {"one": b"one\n", "two": b"\n\n", "three": b"a\r\nb\nc", "empty": b""}
        old_measures, new_measures = file_measures(before, after, blobs.__getitem__)
        folders, total = folder_measures(new_measures)
        self.assertEqual(folders[b"src"], Counts(1, 0))
        self.assertEqual(folders[b"new"], Counts(0, 0))
        self.assertEqual(total, Counts(5, 5))
        self.assertEqual(folder_measures(old_measures)[1], Counts(5, 6))
        self.assertEqual(total, (sum(f.files for f in folders.values()), sum(f.lines for f in folders.values())))
        page = evidence_html(before, after, blobs.__getitem__, "00-baseline", "09-final", "recorded")
        for label, state in ((". (root)", "grew"), ("src/", "shrank"), ("src/deep/", "same"),
                             ("new/", "new"), ("new/sub/", "new"), ("gone/", "removed"), ("Total", "shrank")):
            row = page.split("<th>" + label + "</th>", 1)[1].split("</tr>", 1)[0]
            self.assertIn('class="badge %s">%s<' % (state, state), row)
        self.assertIn("<th>Total</th><td>5</td><td>5</td><td>6</td><td>5</td><td>-1</td>", page)

    def test_html_escaping_public_names_and_recorded_outcome_round_trip(self):
        names = NameMap({"Copper draft": "private-folder", "Old note": "private-note"})
        before = {b"Copper draft/Old note": (FILE, "source"), b"gone<.bin": (FILE, "bin"),
                  b"side.txt": (FILE, "old")}
        after = {b"new/<entry>&{{NAME}}": (FILE, "source"), b"fresh/.env": (FILE, "protected"),
                 b"side.txt": (FILE, "new")}
        blobs = {"source": b"one", "old": b"\x00", "new": b"text", "bin": b"\xff"}
        outcome = ("VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES\n"
                   "Still failing (approved at the baseline): check <x> — 2 (baseline: 2)\n"
                   "Not verified (accepted by the owner): A & B — <script> and {{VALUE}}")
        page = evidence_html(before, after, blobs.__getitem__, "r3-00-baseline", "r3-08-final", outcome, names)
        self.assertEqual(unescape(page.split('<pre class="outcome">', 1)[1].split("</pre>", 1)[0]), outcome)
        for word in ("r3-00-baseline", "r3-08-final", "→ moved from private-folder/private-note",
                     "&lt;entry&gt;&amp;", "✗ removed", "binary", "not read", "~ edited",
                     "Ignored files and nested repositories", "does not prove the absence of reads"):
            self.assertIn(word, page)
        for word in ("ALL GREEN", "Copper draft", "Old note", "<entry>"):
            self.assertNotIn(word, page)
        self.assertFalse(PLACEHOLDER.search(page))
        self.assertFalse(SCRIPT.search(page))
        self.assertEqual(static_problems(page), [])

    def test_unmapped_private_outcome_refused_without_rewording_it(self):
        with self.assertRaisesRegex(ValueError, "confidential name"):
            evidence_html({}, {}, None, "00-baseline", "03-final", "Not verified: Copper draft",
                          NameMap({"Copper draft": "private-folder"}))

    def test_ambiguous_pairs_remain_visible_as_removed_and_new(self):
        before = {b"old/a": (FILE, "duplicate"), b"old/b": (FILE, "duplicate")}
        after = {b"new/c": (FILE, "duplicate"), b"other": (FILE, "fresh")}
        page = evidence_html(before, after, {"duplicate": b"data", "fresh": b"new"}.__getitem__,
                             "00-baseline", "03-final", "recorded")
        self.assertEqual(page.count("✗ removed ·"), 2)
        self.assertEqual(page.count("+ new ·"), 2)
        self.assertNotIn("→ moved from", page)

    def test_limit_paragraph_has_space_above_it_after_either_tree(self):
        for before in ({}, {b"removed": (FILE, "gone")}):
            with self.subTest(removed=bool(before)):
                page = evidence_html(before, {b"kept": (FILE, "here")}, lambda _: b"text",
                                     "00-baseline", "02-final", "recorded")
                last_tree, ending = page.rsplit('<pre class="tree">', 1)[1].split("</pre>", 1)
                self.assertIn("removed" if before else "kept", last_tree)
                self.assertTrue(ending.lstrip().startswith('<p class="limit">The comparison covers'))
                self.assertRegex(page, r"\.limit\s*\{\s*margin-top:\s*2mm;\s*\}")

    def test_long_and_unicode_names_sort_by_folder_and_survive_static_policy(self):
        leaf = "文" * 75 + "&<x>"
        paths = ["src-old/f", "src/Sub/" + leaf, "src/" + leaf, "مرحبا/نص", "A/\u03c0", "α/名"]
        tree = {p.encode("utf-8"): (FILE, str(n)) for n, p in enumerate(paths)}
        page = evidence_html({}, tree, lambda _: b"x\ny", "00-baseline", "07-final", "recorded")
        labels = ["<th>" + s + "</th>" for s in (". (root)", "A/", "src/", "src/Sub/", "src-old/", "α/", "مرحبا/")]
        offsets = [page.index(label) for label in labels]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(unescape(page).count(leaf), 2)
        self.assertEqual(page.count("+ new · 2 lines"), len(paths))
        self.assertIn("<th>Total</th><td>0</td><td>6</td><td>0</td><td>12</td>", page)
        self.assertEqual(static_problems(page), [])
        self.assertFalse(SCRIPT.search(page))
        self.assertFalse(PLACEHOLDER.search(page))


if __name__ == "__main__":
    unittest.main()
