"""Plan measurements of saved files, using synthetic metadata and working files."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
from checkpoint import Found
from gitrun import blob_id
from migration_measure import FileMeasure
from plan_changes import PlanError
import plan_measure
import plan_file_reader


@contextmanager
def forbid_file_opens(*files):
    """Observe actual file descriptors, including aliases with a different spelling."""
    protected = {(info.st_dev, info.st_ino) for info in map(os.stat, files)}
    real_open = os.open

    def observed(*args, **kwargs):
        fd = real_open(*args, **kwargs)
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino) in protected:
            os.close(fd)
            raise AssertionError("opened a protected inode")
        return fd

    with patch.object(os, "open", observed):
        yield


class PlanProtection(unittest.TestCase):
    def test_known_shared_git_objects_are_protected_independent_of_entry_order(self):
        entries = (b"100644 A 0\tlib/plain\0" b"100644 A 2\t.env.LOCAL\0"
                   b"100644 B 0\tordinary\0" b"100644 C 0\tsettings/CREDENTIALS.json\0")
        paths = plan_measure.index_protection(entries)
        self.assertEqual(paths, {b"lib/plain", b".env.LOCAL", b"settings/CREDENTIALS.json"})


@unittest.skipUnless(os.name == "posix", "working-file measurement uses POSIX descriptors")
class WorkingMeasurements(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()

    def write(self, name, data):
        file = self.project / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def measure(self, *paths, ignored=(), git=False):
        found = Found([os.fsencode(p) for p in paths], [os.fsencode(p) for p in ignored], [], None)
        return plan_measure.measure_saved(self.project, found, git)

    def test_documents_proof_old_plan_reports_and_text_encodings_all_count(self):
        files = {"docs/guide.md": b"one\r\ntwo", "old/plan.html": b"line", "reports/test.txt": b"x\n\n",
                 "proof/trace": "α\r\nβ\nγ".encode("utf-16"), "empty": b"", "proof/image": b"\x00bad"}
        for name, data in files.items():
            self.write(name, data)
        self.assertEqual(list(self.measure(*files).values()), [
            FileMeasure("text", 2), FileMeasure("text", 1), FileMeasure("text", 2),
            FileMeasure("text", 3), FileMeasure("text", 0), FileMeasure("binary", 0)])

    def test_secret_link_targets_hard_links_and_git_aliases_never_opened(self):
        protected = self.write("config/private.txt", b"invented\n")
        os.link(protected, self.project / "other")
        (self.project / ".env").symlink_to("config/private.txt")
        (self.project / "indirect").symlink_to("config")
        (self.project / "hidden.key").symlink_to("indirect/private.txt")
        ordinary = self.write("read-me", b"ok")
        self.write("ordinary-copy", b"other\n")
        self.write("indexed.key", b"other\n")
        (self.project / "link").symlink_to("indexed.key")
        oid = blob_id(b"other\n", 40)
        records = ("100644 %s 0\tindexed.key\0" "100644 %s 0\tordinary-copy\0") % (oid, oid)
        real_open = os.open
        opened = []
        def observed(name, flags, *args, **kwargs):
            if not flags & os.O_DIRECTORY:
                opened.append(os.fsdecode(name))
            return real_open(name, flags, *args, **kwargs)
        with patch.object(plan_measure, "git") as index, patch.object(os, "open", observed):
            index.return_value.stdout = records.encode()
            result = self.measure("config/private.txt", "other", "ordinary-copy", "read-me",
                                  "indexed.key", ".env", "link", ignored=("hidden.key",), git=True)
        self.assertCountEqual(opened, [ordinary.name])
        self.assertEqual(result[b"read-me"], FileMeasure("text", 1))
        self.assertEqual(result[b"link"].kind, "symbolic link")
        for key in (b"config/private.txt", b"other", b"ordinary-copy", b"indexed.key"):
            self.assertEqual(result[key], FileMeasure("secret file", 0))

    def test_ignored_secret_hard_link_never_opened_even_if_only_ordinary_alias_is_saved(self):
        ordinary = self.write("normal", b"x")
        os.link(ordinary, self.project / "ignored.pem")
        with patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")):
            self.assertEqual(self.measure("normal", ignored=("ignored.pem",))[b"normal"],
                             FileMeasure("secret file", 0))

    def test_index_secret_oid_extends_to_separate_alias_of_a_secret_link_target(self):
        self.write("normal", b"x")
        self.write("copy", b"x")
        (self.project / ".env").symlink_to("normal")
        oid = blob_id(b"x", 40)
        records = ("100644 %s 0\tnormal\0" "100644 %s 0\tcopy\0") % (oid, oid)
        with patch.object(plan_measure, "git") as index, \
                patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")):
            index.return_value.stdout = records.encode()
            self.assertEqual(self.measure("copy", "normal", ignored=(".env",), git=True)[b"copy"].kind, "secret file")

    def test_missing_and_unreadable_stop_but_an_unknown_hard_link_counts(self):
        with self.assertRaisesRegex(PlanError, "cannot"):
            self.measure("absent")
        file = self.write("ordinary", b"unprintable fixture")
        with patch.object(plan_file_reader, "read_bytes", side_effect=PermissionError("unprintable fixture")), \
                self.assertRaisesRegex(PlanError, "cannot") as refusal:
            self.measure("ordinary")
        self.assertNotIn("unprintable fixture", str(refusal.exception))
        os.link(file, self.project / "unknown-alias")
        self.assertEqual(self.measure("ordinary")[b"ordinary"], FileMeasure("text", 1))

    def test_separate_untracked_files_count_with_equal_or_different_sizes(self):
        secret = self.write("private.key", b"synthetic")
        for data in (b"synthetic", b"different"):
            with self.subTest(same=data == b"synthetic"):
                self.write("ordinary", data)
                with forbid_file_opens(secret):
                    result = self.measure("ordinary", "private.key")
                self.assertEqual(result[b"ordinary"], FileMeasure("text", 1))
                self.assertEqual(result[b"private.key"], FileMeasure("secret file", 0))
        self.write("ordinary", b"line one\nline two")
        self.assertEqual(self.measure("ordinary", "private.key")[b"ordinary"], FileMeasure("text", 2))

    def test_stale_differing_index_entries_do_not_exclude_separate_ordinary_files(self):
        secret = self.write("private.key", b"fixture")
        self.write("plain", b"fixture")
        with patch.object(plan_measure, "git") as index, forbid_file_opens(secret):
            index.return_value.stdout = b"100644 A 0\tprivate.key\0" b"100644 B 0\tplain\0"
            result = self.measure("plain", "private.key", git=True)
        self.assertEqual(result[b"plain"], FileMeasure("text", 1))
        self.assertEqual(result[b"private.key"], FileMeasure("secret file", 0))

    def test_changes_and_swaps_during_read_refused(self):
        file = self.write("folder/ordinary", b"first")
        original = plan_file_reader.read_bytes
        for when in ("rewrite", "replace", "parent replaced"):
            def changing(handle):
                data = original(handle)
                if when == "rewrite":
                    file.write_bytes(b"other")
                elif when == "replace":
                    self.write("swap", data).replace(file)
                else:
                    directory = self.project / "folder"
                    directory.rename(self.project / "was")
                    directory.symlink_to(self.project / "was")
                return data
            with self.subTest(when=when), patch.object(plan_file_reader, "read_bytes", changing), \
                    self.assertRaisesRegex(PlanError, "changed|cannot"):
                self.measure("folder/ordinary")

    def test_parent_link_stops_and_outside_secret_link_keeps_its_link_label(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other)
            (outside / "leaf").write_bytes(b"never")
            (self.project / "bad").symlink_to(outside, target_is_directory=True)
            with patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")):
                with self.assertRaisesRegex(PlanError, "cannot|link"):
                    self.measure("bad/leaf")
                (self.project / ".env").symlink_to(outside / "leaf")
                self.assertEqual(self.measure(".env")[b".env"], FileMeasure("symbolic link", 0))


@unittest.skipUnless(sys.platform == "darwin", "the supported plan helper runs on macOS")
class PlanMeasurementCLI(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name).resolve()
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / "cfg"),
                                      "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)

    def test_git_and_plain_project_refuse_protected_ignore_file_before_git_and_read_ignored_secret_metadata(self):
        import checkpoint
        import plan_trees
        for tracked in (False, True):
            with self.subTest(tracked=tracked), tempfile.TemporaryDirectory() as temp:
                project = Path(temp).resolve()
                if tracked:
                    subprocess.run(["git", "init", "-q", str(project)], check=True)
                folder = project / "hidden"
                folder.mkdir()
                (folder / ".env").write_bytes(b"hidden\n")
                rules = project / ".gitignore"
                os.link(folder / ".env", rules)
                with patch.object(checkpoint, "current_inventory_view", side_effect=AssertionError("Git called")), \
                        self.assertRaisesRegex(PlanError, "ignore rule"):
                    plan_trees.build_plan(project, [])
                rules.unlink()
                rules.write_bytes(b"hidden/\n")
                os.link(folder / ".env", project / "normal")
                (project / "small.txt").write_bytes(b"x\ny")
                read = plan_file_reader.read_bytes
                def observed(handle):
                    self.assertFalse(os.path.samestat(os.fstat(handle), (folder / ".env").stat()))
                    return read(handle)
                with patch.object(plan_file_reader, "read_bytes", observed):
                    html = plan_trees.build_plan(project, [])
                self.assertIn("secret file", html)
                self.assertIn("small.txt", html)

    def test_folder_swap_to_link_after_admission_refused_before_reading_bytes(self):
        import checkpoint
        import plan_trees
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            (project / "folder").mkdir()
            (project / "folder/normal").write_bytes(b"ordinary fixture")
            survey = checkpoint.survey
            def swapped(*args):
                found = survey(*args)
                (project / "folder").rename(project / "outside-name")
                (project / "folder").symlink_to(project / "outside-name", target_is_directory=True)
                return found
            with patch.object(checkpoint, "survey", swapped), \
                    patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")), \
                    self.assertRaisesRegex(PlanError, "changed|cannot"):
                plan_trees.build_plan(project, [])

    def test_removed_index_secret_allows_git_ignore_rules_and_protects_equal_index_blob(self):
        import plan_trees
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            subprocess.run(["git", "init", "-q", str(project)], check=True)
            secret, rule = project / ".eNv", project / ".gitignore"
            for path in (secret, rule):
                path.write_bytes(b"synthetic-ignored-file\n")
            subprocess.run(["git", "add", "--", secret.name, rule.name], cwd=project, check=True)
            secret.unlink()
            (project / "synthetic-ignored-file").write_bytes(b"fixture")
            with forbid_file_opens(rule):
                page = plan_trees.build_plan(project, [])
            self.assertIn("synthetic-ignored-file</td><td>[ignored]", page)
            self.assertIn('.gitignore</td><td>unchanged</td><td class="num">secret file</td>', page)

    def test_repository_info_exclude_alias_refused_before_git_consults_rules(self):
        import checkpoint
        import plan_trees
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            subprocess.run(["git", "init", "-q", str(project)], check=True)
            secret = project / ".env"
            secret.write_bytes(b"synthetic-ignored-file\n")
            rule = project / ".git/info/exclude"
            rule.parent.mkdir(exist_ok=True)
            if rule.exists():
                rule.unlink()
            os.link(secret, rule)
            with patch.object(checkpoint, "current_inventory_view", side_effect=AssertionError("Git survey called")), \
                    self.assertRaisesRegex(PlanError, "ignore rule file"):
                plan_trees.build_plan(project, [])


    def test_configured_and_xdg_global_excludes_preserve_ordinary_rules_and_refuse_aliases(self):
        import checkpoint
        import plan_trees
        for configured in (False, True):
            with self.subTest(configured=configured), tempfile.TemporaryDirectory() as temp:
                project = Path(temp).resolve()
                subprocess.run(["git", "init", "-q", str(project)], check=True)
                rule = self.home / ("global-ignore" if configured else "cfg/git/ignore")
                rule.parent.mkdir(parents=True, exist_ok=True)
                rule.write_bytes(b"excluded.txt\n")
                if configured:
                    subprocess.run(["git", "config", "core.excludesFile", str(rule)], cwd=project, check=True)
                (project / "excluded.txt").write_bytes(b"ignored")
                (project / "included.txt").write_bytes(b"visible")
                page = plan_trees.build_plan(project, [])
                self.assertIn("excluded.txt</td><td>[ignored]", page)
                self.assertIn("included.txt</td><td>unchanged", page)
                secret = project / "private.key"
                os.link(rule, secret)
                with patch.object(checkpoint, "current_inventory_view", side_effect=AssertionError("survey called")), \
                        self.assertRaisesRegex(PlanError, "ignore rule"):
                    plan_trees.build_plan(project, [])
                # Remove this disposable rule before the other case uses a different location.
                rule.unlink()


    def test_empty_survey_detects_creation_and_disappearance_after_admission(self):
        import checkpoint
        import plan_trees
        for operation in ("creation", "disappearance"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as temp:
                project = Path(temp).resolve()
                leaf = project / "sole.txt"
                if operation == "disappearance":
                    leaf.write_bytes(b"initial")
                survey = checkpoint.survey
                def changed(*args):
                    if operation == "disappearance":
                        leaf.unlink()
                    found = survey(*args)
                    self.assertEqual(found.files, [])
                    if operation == "creation":
                        leaf.write_bytes(b"arrived")
                    return found
                with patch.object(checkpoint, "survey", changed), self.assertRaisesRegex(PlanError, "changed"):
                    plan_trees.build_plan(project, [])

    def test_ignored_intermediate_alias_and_missing_secret_target_rechecked_at_end(self):
        import plan_trees
        for missing in (False, True):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as temp:
                project = Path(temp).resolve()
                (project / "hidden").mkdir()
                alias = project / "hidden/alias"
                (project / ".env").symlink_to("hidden/alias")
                if not missing:
                    alias.symlink_to("target")
                    (project / "hidden/target").write_bytes(b"long fictional bytes")
                (project / ".gitignore").write_bytes(b"hidden/\n")
                (project / "ordinary").write_bytes(b"abc")
                check = plan_file_reader.ProjectReader.verify
                def change(reader, paths):
                    if not paths:  # mutate only at the final recheck, after content was measured
                        return check(reader, paths)
                    if not missing:
                        alias.unlink()
                    alias.symlink_to("../ordinary")
                    return check(reader, paths)
                with patch.object(plan_file_reader.ProjectReader, "verify", change), \
                        self.assertRaisesRegex(PlanError, "changed|appeared"):
                    plan_trees.build_plan(project, [])

    def cli_project(self, ignores, files):
        project = self.home / "project"
        project.mkdir()
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        (project / ".gitignore").write_text(ignores, encoding="utf-8")
        for relative, data in files.items():
            path = project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        subprocess.run(["git", "add", "-A"], cwd=project, check=True)
        return project

    def cli(self, project, *options):
        return subprocess.run([sys.executable, "-IB", str(SCRIPTS / "plan_trees.py"),
                               "--project", str(project), *options], input="[]", text=True,
                              capture_output=True, timeout=15)

    def check_cli_counts(self, project, rows, files, lines):
        done = self.cli(project)
        self.assertEqual(done.returncode, 0, done.stderr)
        for name, count in rows.items():
            row = ('<td class="path">%s</td><td>unchanged</td><td class="num">%s</td>'
                   '<td class="num">%s</td>' % (name, count, count))
            self.assertTrue(row in done.stdout, "wrong line counts for " + name)
        cover = '<th>Before (measured)</th><td class="num">%d</td><td class="num">%d</td>' % (files, lines)
        self.assertTrue(cover in done.stdout, "wrong measured project total")
        return done.stdout

    def test_p1_equal_size_ignored_secret_and_unrelated_saved_note(self):
        project = self.cli_project(".env\n", {".env": b"KEY=abcdefgh\n", "notes.md": b"hello world.\n"})
        self.check_cli_counts(project, {"notes.md": 1, ".gitignore": 1}, files=2, lines=2)

    def test_p2_package_store_hard_link_to_ignored_nested_ignore_file(self):
        project = self.cli_project("node_modules/\n", {"notes.md": b"a\nb\n"})
        store = self.home / "store-file"
        store.write_bytes(b"dist\n")
        rule = project / "node_modules/.pnpm/x@1/node_modules/x/.gitignore"
        rule.parent.mkdir(parents=True)
        os.link(store, rule)
        self.check_cli_counts(project, {"notes.md": 2, ".gitignore": 1}, files=2, lines=3)

    def test_p3_ignored_package_rule_and_secret_have_same_size(self):
        project = self.cli_project("node_modules/\n.env\n", {".env": b"K=12\n", "notes.md": b"a\nb\n"})
        rule = project / "node_modules/x/.gitignore"
        rule.parent.mkdir(parents=True)
        rule.write_bytes(b"dist\n")
        self.check_cli_counts(project, {"notes.md": 2, ".gitignore": 2}, files=2, lines=4)

    def test_p4_git_uses_ordinary_symlink_at_default_global_ignore_location(self):
        project = self.cli_project("", {"notes.md": b"a\nb\n"})
        (project / "global.tmp").write_bytes(b"ignored")
        ordinary = self.home / "ordinary-rules"
        ordinary.write_bytes(b"global.tmp\n")
        default = self.home / ".config/git/ignore"
        default.parent.mkdir(parents=True)
        default.symlink_to(ordinary)
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
            page = self.check_cli_counts(project, {"notes.md": 2, ".gitignore": 0}, files=2, lines=2)
        self.assertIn("global.tmp</td><td>[ignored]", page)

    def test_p5_ignored_secret_symlink_to_outside_file(self):
        project = self.cli_project(".env\n", {"notes.md": b"a\nb\n"})
        outside = self.home / "outside"
        outside.write_bytes(b"synthetic outside\n")
        (project / ".env").symlink_to(outside)
        page = self.check_cli_counts(project, {"notes.md": 2, ".gitignore": 1}, files=2, lines=3)
        self.assertIn(".env</td><td>[ignored]", page)

    def test_p6_empty_package_initializer_with_empty_ignored_secret(self):
        project = self.cli_project(".env\n", {"pkg/__init__.py": b"", ".env": b""})
        self.check_cli_counts(project, {"pkg/__init__.py": 0, ".gitignore": 1}, files=2, lines=1)

    def test_tracked_empty_blob_separate_empty_file_and_empty_hard_link(self):
        import plan_trees
        project = self.cli_project("", {"private.key": b"", "ordinary.txt": b""})
        os.link(project / "private.key", project / "ordinary-link")
        with forbid_file_opens(project / "private.key"):
            page = plan_trees.build_plan(project, [])
        for name, count in (("private.key", "secret file"), ("ordinary-link", "secret file"), ("ordinary.txt", "0")):
            self.assertIn('%s</td><td>unchanged</td><td class="num">%s</td>' % (name, count), page)

    def test_forbidden_inodes_at_root_in_ignored_directory_at_link_endpoints_and_in_index(self):
        import plan_trees
        project = self.cli_project("ignored/\n", {"private.key": b"shared index object\n",
                                                  "indexed-twin": b"shared index object\n"})
        (project / ".env").write_bytes(b"root fixture\n")
        os.link(project / ".env", project / "root-alias")
        ignored = project / "ignored"
        ignored.mkdir()
        (ignored / ".env").write_bytes(b"hidden fixture\n")
        os.link(ignored / ".env", project / "hidden-alias")
        (project / "local-end").write_bytes(b"link fixture\n")
        (project / "local.key").symlink_to("local-end")
        external = self.home / "outside"
        external.write_bytes(b"outside fixture\n")
        (project / "outside.key").symlink_to(external)
        os.link(external, project / "outside-alias")
        protected = [".env", "root-alias", "hidden-alias", "local-end", "outside-alias",
                     "private.key", "indexed-twin"]
        with forbid_file_opens(*(project / name for name in protected)):
            page = plan_trees.build_plan(project, [])
        for name in protected:
            self.assertIn('%s</td><td>unchanged</td><td class="num">secret file</td>' % name, page)
        for name in ("local.key", "outside.key"):
            self.assertIn('%s</td><td>unchanged</td><td class="num">symbolic link</td>' % name, page)

    def test_unresolved_secret_links_remain_links(self):
        project = self.cli_project("", {"notes.md": b"one\ntwo\n"})
        (project / "absent.key").symlink_to("missing")
        (project / "loop.key").symlink_to("ordinary-link")
        (project / "ordinary-link").symlink_to("loop.key")
        self.check_cli_counts(project, {"absent.key": "symbolic link", "loop.key": "symbolic link",
                                        "ordinary-link": "symbolic link", "notes.md": 2}, files=5, lines=2)

    def test_unreadable_saved_file_error_names_only_its_displayed_path(self):
        project = self.cli_project("", {"HiddenName/data.txt": b"fictional body\n"})
        filename = project / "HiddenName/data.txt"
        names = self.home / "names.json"
        names.write_text('{"HiddenName": "private-folder"}', encoding="utf-8")
        filename.chmod(0)
        self.addCleanup(filename.chmod, 0o600)
        for options, shown in (((), "HiddenName/data.txt"), (("--name-map", str(names)), "private-folder/data.txt")):
            with self.subTest(shown=shown):
                done = self.cli(project, *options)
                self.assertEqual(done.returncode, 1)
                self.assertFalse(done.stdout)
                self.assertIn(shown, done.stderr)
                self.assertNotIn("fictional body", done.stderr)
                self.assertNotIn(str(project), done.stderr)
                if options:
                    self.assertNotIn("hiddenname", done.stderr.lower())

    def test_disappearing_saved_file_is_named_even_when_git_omits_it(self):
        import checkpoint
        import plan_trees
        from private_names import NameMap

        project = self.cli_project("", {"HiddenName/data.txt": b"fixture\n"})
        file = project / "HiddenName/data.txt"
        survey = checkpoint.survey

        def remove_then_survey(*args):
            file.unlink()
            found = survey(*args)
            self.assertNotIn(b"HiddenName/data.txt", found.files)
            return found

        with patch.object(checkpoint, "survey", remove_then_survey), self.assertRaises(PlanError) as refusal:
            plan_trees.build_plan(project, [], NameMap({"HiddenName": "private-folder"}))
        self.assertIn("private-folder/data.txt", str(refusal.exception))
        self.assertNotIn("HiddenName", str(refusal.exception))

    def test_mapped_file_disappearing_during_admission_or_git_survey_is_named(self):
        import checkpoint
        import plan_trees
        from private_names import NameMap

        project = self.cli_project("", {"HiddenName/data.txt": b"fixture\n"})
        file = project / "HiddenName/data.txt"
        listdir = os.listdir
        walk_disk = checkpoint.walk_disk

        def remove_after_listing(folder):
            names = listdir(folder)
            if "data.txt" in names:
                file.unlink()
            return names

        def remove_after_walk(root):
            inventory = walk_disk(root)
            file.unlink()
            return inventory

        for phase, removal in (("admission", patch.object(os, "listdir", remove_after_listing)),
                               ("survey", patch.object(checkpoint, "walk_disk", remove_after_walk))):
            with self.subTest(phase=phase):
                file.write_bytes(b"fixture\n")
                with removal, self.assertRaises(PlanError) as refusal:
                    plan_trees.build_plan(project, [], NameMap({"HiddenName": "private-folder"}))
                self.assertIn("private-folder/data.txt", str(refusal.exception))
                self.assertNotIn("HiddenName", str(refusal.exception))
