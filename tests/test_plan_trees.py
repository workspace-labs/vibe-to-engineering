"""Full plan inventories share the measured checkpoint topology with one explicit projection."""
import json
import contextlib
import io
from collections import Counter
from html import unescape
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from support import ROOT, identities, write

SCRIPTS = ROOT / "skills/vibe-to-engineering/scripts"
with patch.object(sys, "path", [str(SCRIPTS)] + sys.path):
    import checkpoint
    from plan_changes import PlanError, parse_changes, project_changes
    from migration_measure import FileMeasure
    import plan_trees
    import render_pdf
    from private_names import NameMap


def render_plan(found, changes, state, names=None):
    measured = {path: FileMeasure("text", 2) for path in found.files}
    return plan_trees.render_plan(found, changes, state, names, measured=measured)


def blocks(page):
    return tuple(page.split('id="full-tree-' + side + '"', 1)[1].split('</section>', 1)[0]
                 for side in ("before", "after"))


def file_rows(page):
    table = page.split('id="files"', 1)[1].split("</tbody>", 1)[0]
    cells = re.findall(r'<tr(?: class="grouped")?><td class="path">([^<]*)</td><td>([^<]*)</td>', table)
    return [(unescape(path), unescape(mark)) for path, mark in cells]


class PlanTrees(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name)
        self.found = checkpoint.Found([b"src/a", b"src/b", b"src/c", b"src/d", b"src/e"],
                                      [b"cache/x", b"cache/y", b"src/tmp"], [b"vendor/"], None)

    def changes(self, data, names=None):
        return parse_changes(data, self.project, names)

    def apply(self, data):
        folded = {row.path for row in plan_trees.layout(self.found.files, ignored=self.found.ignored,
                                                        nested=self.found.nested) if row.kind == "folded"}
        return project_changes(self.found, self.changes(data), folded)

    def test_full_projection_and_totals_each_account_for_the_inventory(self):
        data = [{"op": "edit", "lines": 3, "from": "src/a"}, {"op": "remove", "from": "src/b"},
                {"op": "move", "from": "src/c", "to": "app/c"},
                {"op": "split", "lines": [1, 2], "from": "src/d", "to": ["lib/one", "lib/two"]},
                {"op": "new", "lines": 1, "to": "README.md"}]
        result = self.apply(data)
        self.assertEqual(result.totals, dict(before=5, unchanged=1, edited=1, moved=1, split=1,
                                              removed=1, new=3, retained=0, after=6))
        self.assertEqual(set(result.before), set(self.found.files))
        self.assertEqual(set(result.after), {b"src/e", b"src/a", b"app/c", b"lib/one", b"lib/two", b"README.md"})
        page = render_plan(self.found, self.changes(data), True)
        before, after = blocks(page)
        for value in ("→ moves to app/c", "→ splits into lib/one, lib/two", "✗ removed", "~ edited"):
            self.assertIn(value, before)
        for value in ("→ moved from src/c", "+ new (split from src/d)", "~ edited", 'class="unchanged"', "README.md"):
            self.assertIn(value, after)
        for block in (before, after):
            for value in ("[ignored — 2 files]", "[ignored]", "[nested repository]", "[the skill&#x27;s own folder]"):
                self.assertIn(value, block)
            self.assertNotIn("├── x", block)
        table = page.split('id="files"', 1)[1].split("</tbody>", 1)[0]
        for path, state in {"src/c": "→ moves to app/c", "app/c": "→ moved from src/c",
                            "src/d": "→ splits into lib/one, lib/two", "lib/one": "+ new (split from src/d)",
                            "README.md": "+ new", "src/e": "unchanged", "cache/": "[ignored — 2 files]"}.items():
            self.assertIn('>%s</td><td>%s</td>' % (path, state), table)
        self.assertNotIn("{{FILE_PATH}}", table)
        self.assertNotIn("{{FILE_LINES", table)
        self.assertEqual(table.count('class="num">2</td>'), 8)
        self.assertIn('>app/c</td><td>→ moved from src/c</td><td class="num">—</td><td class="num">2</td>', table)

    def test_retained_split_source_counted_once_on_each_side(self):
        changes = [{"op": "split", "lines": [1, 2, 3], "from": "src/a", "to": ["src/a", "new1", "new2"]}]
        result = self.apply(changes)
        self.assertEqual((result.totals["split"], result.totals["retained"], result.totals["new"],
                          result.totals["after"]), (1, 1, 2, 7))
        self.assertIn("split source retained", result.after[b"src/a"][1])

    def test_large_plan_groups_the_highest_unchanged_folder_and_keeps_the_full_trees(self):
        saved = [b"index.py"] + [("archive/series/item-%03d" % i).encode() for i in range(400)]
        page = render_plan(checkpoint.Found(saved, [], [], None),
                           self.changes([{"op": "edit", "lines": 3, "from": "index.py"}]), False)
        cells = re.findall(r"\{\{FILE_(?:LINES|HOLDS)_(?:NOW|AFTER)_\d+\}\}", page)
        self.assertEqual(len(cells), 4)
        self.assertTrue(all("HOLDS" in cell for cell in cells))
        self.assertIn('>archive/</td><td>400 files, unchanged</td><td class="num">800</td><td class="num">800</td>', page)
        self.assertEqual(file_rows(page), [("archive/", "400 files, unchanged"), ("index.py", "~ edited")])
        for tree in blocks(page):
            self.assertEqual(len(re.findall(r"item-\d{3}  unchanged", tree)), 400)
            self.assertIn("index.py  ~ edited", tree)

    def test_grouping_threshold_counts_only_saved_before_files(self):
        saved = [("keep/file-%03d" % i).encode() for i in range(99)]
        plus = self.changes([{"op": "new", "lines": 1, "to": "root.txt"}])
        def rows(files):
            found = checkpoint.Found(files, [b"logs/ignored"], [b"repo/"], None)
            return file_rows(render_plan(found, plus, True))
        self.assertNotIn("keep/", dict(rows(saved)))
        at_threshold = rows(saved + [b"one"])
        self.assertIn(("keep/", "99 files, unchanged"), at_threshold)
        self.assertIn(("one", "unchanged"), at_threshold)

    def test_mixed_folders_cover_each_before_file_once_beside_destinations_and_exclusions(self):
        archived = [("Archive/decade/%03d" % i).encode() for i in range(100)]
        saved = archived + [b"root", b"src/old", b"src/remove", b"src/pair", b"src/kept/<&>/file",
                            b"src-old/a", b"dst/here", b"dst/keep/a", b"newplace/here", b"parts/here"]
        changes = [{"op": "move", "from": "src/old", "to": "dst/moved"},
                   {"op": "split", "lines": [1, 2], "from": "src/pair", "to": ["src/pair", "parts/other"]},
                   {"op": "remove", "from": "src/remove"}, {"op": "new", "lines": 1, "to": "newplace/file"}]
        found = checkpoint.Found(saved, [b"Archive/temp", b"Archive/logs/x"], [b"Archive/repo/"], None)
        names = NameMap({"Archive": "private-folder"})
        page = render_plan(found, self.changes(changes, names), True, names)
        rows = file_rows(page)
        marks = dict(rows)
        expected_groups = {"private-folder/": 100, "src/kept/": 1, "src-old/": 1, "dst/keep/": 1}
        coverage = Counter()
        public_files = [path.decode().replace("Archive/", "private-folder/") for path in saved]
        for path, mark in rows:
            if path in expected_groups:
                members = [name for name in public_files if name.startswith(path)]
                count = expected_groups[path]
                self.assertEqual(len(members), count)
                self.assertEqual(mark, "%d %s, unchanged" % (count, "file" if count == 1 else "files"))
                coverage.update(members)
            elif path in public_files:
                coverage[path] += 1
        self.assertTrue(expected_groups.keys() <= marks.keys())
        self.assertEqual(coverage, Counter(public_files))
        for path in ("root", "dst/here", "newplace/here", "parts/here"):
            self.assertEqual(marks[path], "unchanged")
        for dest in ("dst/moved", "newplace/file", "parts/other"):
            self.assertIn(dest, marks)
        for path in ("src/", "dst/", "parts/", "newplace/"):
            self.assertNotIn(path, marks)
        self.assertEqual(marks["private-folder/temp"], "[ignored]")
        self.assertEqual(marks["private-folder/logs/"], "[ignored — 1 file]")
        self.assertEqual(marks["private-folder/repo/"], "[nested repository]")
        self.assertEqual(marks[".vibe-to-engineering/"], "[the skill's own folder]")
        self.assertNotIn("Archive/", page)

    def test_after_tree_preserves_measured_folding_when_last_saved_file_leaves(self):
        found = checkpoint.Found([b"mixed/moving"], [b"mixed/visible.tmp", b"adjacent/hidden.tmp"], [], None)
        data = [{"op": "move", "from": "mixed/moving", "to": "moved"}]
        for block in blocks(render_plan(found, self.changes(data), False)):
            self.assertIn("visible.tmp  [ignored]", block)
            self.assertIn("adjacent/  [ignored — 1 file]", block)
            self.assertNotIn("hidden.tmp", block)

    def test_ignored_nested_repository_keeps_parent_open_to_a_sibling(self):
        found = checkpoint.Found([], [b"tools/repository/", b"tools/log.tmp"], [], None)
        data = [{"op": "new", "lines": 1, "to": "tools/notes"}]
        before, after = blocks(render_plan(found, self.changes(data), False))
        for block in (before, after):
            self.assertIn("repository/  [nested repository]", block)
            self.assertIn("log.tmp  [ignored]", block)
        self.assertIn("notes  + new", after)
        with self.assertRaisesRegex(PlanError, "nested repository"):
            render_plan(found, self.changes([{"op": "new", "lines": 1, "to": "tools/repository/notes"}]), False)

    def test_missing_or_duplicate_source_refused(self):
        with self.assertRaisesRegex(PlanError, "missing from the measured inventory"):
            self.apply([{"op": "move", "from": "src/absent", "to": "elsewhere"}])
        with self.assertRaisesRegex(PlanError, "duplicate source"):
            self.apply([{"op": "edit", "lines": 3, "from": "src/a"}, {"op": "remove", "from": "src/a"}])

    def test_protected_entries_and_their_descendants_refused_in_either_direction(self):
        for path in ("src/tmp", "cache/file", "vendor", "VeNdOr/deep/a", ".vibe-to-engineering/a",
                     ".VIBE-TO-ENGINEERING", "src/.git/config"):
            for row in ({"op": "edit", "lines": 3, "from": path}, {"op": "move", "from": "src/a", "to": path}):
                with self.subTest(row=row), self.assertRaisesRegex(PlanError, "ignored|nested|own folder"):
                    self.apply([row])

    def test_all_change_fields_validate_paths(self):
        for path in ("/abs", "../escape", "ok/../no", "C:/x", "C:\\x", "\\\\host\\share", "foo//bar", "./a", "bad\nx"):
            for row in ({"op": "edit", "lines": 3, "from": path}, {"op": "new", "lines": 1, "to": path},
                        {"op": "split", "lines": [1, 2], "from": "src/a", "to": ["safe", path]}):
                with self.subTest(row=row), self.assertRaisesRegex(PlanError, "relative file path"):
                    self.apply([row])

    def test_existing_and_planned_file_directory_and_spelling_collisions_refused(self):
        for data in (
            [{"op": "move", "from": "src/a", "to": "src/A"}],
            [{"op": "new", "lines": 1, "to": "SRC/f"}], [{"op": "new", "lines": 1, "to": "src/a/child"}],
            [{"op": "new", "lines": 1, "to": "src"}], [{"op": "new", "lines": 1, "to": "src/b"}],
            [{"op": "split", "lines": [1, 2], "from": "src/a", "to": ["parts/a", "parts/a"]}],
            [{"op": "new", "lines": 1, "to": "parts/a"}, {"op": "new", "lines": 1, "to": "Parts/b"}],
            [{"op": "new", "lines": 1, "to": "parts"}, {"op": "new", "lines": 1, "to": "parts/a"}],
            [{"op": "new", "lines": 1, "to": "parts/a"}, {"op": "new", "lines": 1, "to": "parts"}],
            [{"op": "new", "lines": 1, "to": "caf\u00e9"}, {"op": "new", "lines": 1, "to": "cafe\u0301"}],
        ):
            with self.subTest(data=data), self.assertRaisesRegex(PlanError, "colliding destination"):
                self.apply(data)

    def test_paths_and_annotations_use_the_same_public_escaped_names(self):
        names = NameMap({"Unpublished": "private-source", "Inbox": "private-folder"})
        found = checkpoint.Found([b"Unpublished", b"<&{{TEST}}>"], [b"Inbox/ignored"], [], None)
        data = [{"op": "move", "from": "private-source", "to": "dest/private-source"}]
        page = render_plan(found, self.changes(data, names), False, names)
        before, after = blocks(page)
        for value in ("Unpublished", "Inbox", "<&{{TEST}}>", "{{TEST}}"):
            self.assertNotIn(value, page)
        for block in (before, after):
            self.assertIn("private-folder/", block)
            self.assertIn("&lt;&amp;&#123;&#123;TEST&#125;&#125;&gt;", block)
        self.assertIn("→ moves to dest/private-source", before)
        self.assertIn("→ moved from private-source", after)
        self.assertEqual(render_pdf.static_problems(page), [])
        with self.assertRaisesRegex(ValueError, "confidential name"):
            # The label is valid, but the declared word occurs in the fixed template.
            render_plan(found, [], False, NameMap({"Measured": "private-word"}))

    def test_unsupported_platforms_refuse_before_project_access(self):
        for platform in ("win32", "linux"):
            with self.subTest(platform=platform), patch.object(sys, "platform", platform), \
                    patch.object(checkpoint, "resolve_project") as project, \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(plan_trees.main(["--project", "absent"]), 1)
                self.assertIn("macOS-only", err.getvalue())
                project.assert_not_called()

    def test_bad_change_schema_refused_before_projection(self):
        for data in ({}, [None], [{"op": "copy"}], [{"op": "edit", "lines": 3, "from": "src/a", "to": "x"}],
                     [{"op": "split", "lines": [1, 2], "from": "src/a", "to": ["one"]}]):
            with self.subTest(data=data), self.assertRaises(PlanError):
                self.apply(data)

    def test_path_controls_and_undecodable_bytes_cannot_forge_a_mark_or_alias_another_name(self):
        saved = [b"item\nforged", "safe\u202eunsafe".encode(), b"byte-\xff", b"byte-\\xff",
                 b"byte-\x80", "byte-\u0080".encode()]
        page = render_plan(checkpoint.Found(saved, [], [], None), [], False)
        for block in blocks(page):
            tree = block.split('<pre class="tree full-tree">', 1)[1].split("</pre>", 1)[0]
            self.assertEqual(len(tree.splitlines()), len(saved))
            for value in (r"item\u000aforged", r"safe\u202eunsafe", r"byte-\xff", r"byte-\\xff",
                          r"byte-\x80", r"byte-\u0080"):
                self.assertIn(value, tree)

    def test_unbounded_inventory_includes_the_last_deep_leaf_and_wraps_long_names(self):
        saved = [("a/b/c/d/e/file-%04d" % i).encode() for i in range(850)]
        page = render_plan(checkpoint.Found(saved, [], [], None), [], False)
        for block in blocks(page):
            self.assertEqual(len(re.findall(r"file-[0-9]{4}", block)), len(saved))
            self.assertIn("file-0849", block)
        self.assertRegex(page, r"pre\.full-tree \{[^}]*white-space: pre-wrap;[^}]*overflow-wrap: anywhere;")
        self.assertRegex(page, r"pre\.full-tree \{[^}]*break-inside: auto;")
        css = re.search(r"--muted: (#\w{6});", page).group(1).lstrip("#")
        rgb = [int(css[i:i+2], 16) / 255 for i in (0, 2, 4)]
        lum = sum(w * (v / 12.92 if v <= 0.04045 else ((v + .055) / 1.055) ** 2.4)
                  for w, v in zip((.2126, .7152, .0722), rgb))
        self.assertGreaterEqual(1.05 / (lum + .05), 4.5)


@unittest.skipUnless(sys.platform == "darwin", "the shipped helper runs on macOS")
class PlanTreesCLI(unittest.TestCase):
    def test_cli_checks_new_destinations_against_real_ignore_rules_without_project_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "project"
            write(project / "some/file", b"sample\n")
            write(project / ".gitignore", b"*.tmp\n")
            (project / "empty").mkdir()
            for git_project in (False, True):
                if git_project:
                    subprocess.run(["git", "init", "-q", str(project)], check=True)
                previous = identities(project)
                for data, refusal in (([{"op": "new", "lines": 1, "to": "absent/x.tmp"}], "ignore rules"),
                                      ([{"op": "new", "lines": 1, "to": "empty"}], "colliding destination"),
                                      ([{"op": "move", "from": "some/file", "to": "dest/file"}], "")):
                    done = subprocess.run([sys.executable, "-IB", str(SCRIPTS / "plan_trees.py"),
                                           "--project", str(project)], input=json.dumps(data).encode("utf-8"),
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
                    with self.subTest(git_project=git_project, data=data):
                        if refusal:
                            self.assertEqual(done.returncode, 1)
                            self.assertIn(refusal, done.stderr.decode())
                            self.assertFalse(done.stdout)
                        else:
                            self.assertEqual(done.returncode, 0, done.stderr)
                            self.assertIn("→ moved from some/file", done.stdout.decode())
                        self.assertEqual(identities(project), previous)
