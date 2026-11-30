"""Plan measurements of saved files, using synthetic metadata and working files."""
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

    def test_missing_unreadable_and_external_hard_link_fail_without_contents(self):
        with self.assertRaisesRegex(PlanError, "cannot"):
            self.measure("absent")
        file = self.write("ordinary", b"unprintable fixture")
        with patch.object(plan_file_reader, "read_bytes", side_effect=PermissionError("unprintable fixture")), \
                self.assertRaisesRegex(PlanError, "cannot") as refusal:
            self.measure("ordinary")
        self.assertNotIn("unprintable fixture", str(refusal.exception))
        os.link(file, self.project / "unknown-alias")
        with self.assertRaisesRegex(PlanError, "hard link"):
            self.measure("ordinary")

    def test_equal_size_untracked_content_refused_without_opening_and_distinct_size_counts(self):
        self.write("private.key", b"synthetic")
        for data in (b"synthetic", b"different"):
            with self.subTest(same=data == b"synthetic"):
                self.write("ordinary", data)
                with patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")), \
                        self.assertRaisesRegex(PlanError, "shared content"):
                    self.measure("ordinary", "private.key")
        self.write("ordinary", b"line one\nline two")
        self.assertEqual(self.measure("ordinary", "private.key")[b"ordinary"], FileMeasure("text", 2))

    def test_stale_differing_index_entries_cannot_clear_equal_size_current_files(self):
        self.write("private.key", b"fixture")
        self.write("plain", b"fixture")
        with patch.object(plan_measure, "git") as index, \
                patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")), \
                self.assertRaisesRegex(PlanError, "shared content"):
            index.return_value.stdout = b"100644 A 0\tprivate.key\0" b"100644 B 0\tplain\0"
            self.measure("plain", "private.key", git=True)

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

    def test_link_in_parent_and_secret_link_outside_fail_before_any_file_is_opened(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other)
            (outside / "leaf").write_bytes(b"never")
            (self.project / "bad").symlink_to(outside, target_is_directory=True)
            with patch.object(plan_file_reader, "read_bytes", side_effect=AssertionError("unexpected read")):
                with self.assertRaisesRegex(PlanError, "cannot|link"):
                    self.measure("bad/leaf")
                (self.project / ".env").symlink_to(outside / "leaf")
                with self.assertRaisesRegex(PlanError, "outside"):
                    self.measure(".env")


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

    def test_removed_index_secret_still_protects_a_working_ignore_rule(self):
        import checkpoint
        import plan_trees
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            subprocess.run(["git", "init", "-q", str(project)], check=True)
            secret, rule = project / ".eNv", project / ".gitignore"
            for path in (secret, rule):
                path.write_bytes(b"synthetic-ignored-file\n")
            subprocess.run(["git", "add", "--", secret.name, rule.name], cwd=project, check=True)
            secret.unlink()
            with patch.object(checkpoint, "current_inventory_view", side_effect=AssertionError("Git survey called")), \
                    self.assertRaisesRegex(PlanError, "ignore rule shares a protected Git object"):
                plan_trees.build_plan(project, [])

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
