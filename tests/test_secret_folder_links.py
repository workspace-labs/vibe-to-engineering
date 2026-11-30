"""Folder aliases in a synthetic app bundle must lead back to folders the secret scan covered."""
import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import enrolled
from emission import read_result
import secretsources


class FolderCoverage(unittest.TestCase):
    def test_only_missing_or_loop_errors_excuse_an_ordinary_link(self):
        # Exercise the actual lookup error policy even on hosts without link creation privileges.
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve()
            alias = project / "notes.txt"
            original_stat = os.stat
            for number in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.EACCES, errno.EIO):
                def target_stat(path, *args, **kwargs):
                    if path == str(alias) or path == alias:
                        raise OSError(number, os.strerror(number), str(alias))
                    return original_stat(path, *args, **kwargs)

                with self.subTest(number=number), \
                        patch.object(os, "walk", return_value=[(str(project), [], [alias.name])]), \
                        patch.object(secretsources, "is_link", return_value=True), \
                        patch.object(os, "stat", target_stat):
                    if number in (errno.ENOENT, errno.ELOOP):
                        self.assertEqual(secretsources.secret_files(project), [])
                    else:
                        with self.assertRaises(secretsources.Fail) as refusal:
                            secretsources.secret_files(project)
                        self.assertIn("link could not be checked", str(refusal.exception))
                        self.assertIn(os.strerror(number), str(refusal.exception))

    def test_folder_link_that_loses_its_target_after_the_walk_still_refuses(self):
        # Model a reported folder link, then make its real target disappear before resolution.
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve()
            alias = project / "Resources"
            alias.mkdir()
            after_walk = []

            def walk(root, **kwargs):
                dirs = [alias.name]
                yield root, dirs, []
                self.assertEqual(dirs, [])
                alias.rmdir()
                after_walk.append(True)

            with patch.object(os, "walk", walk), patch.object(secretsources, "is_link", return_value=True):
                with self.assertRaises(secretsources.Fail) as refusal:
                    secretsources.secret_files(project)
            self.assertIn(str(alias), str(refusal.exception))
            self.assertEqual(after_walk, [True])

    def test_filename_entry_resolving_to_a_directory_still_obeys_folder_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve()
            target = project / "Library"
            target.mkdir()
            # Simulate a link the walker classified with filenames, but the subsequent
            # stat identifies as a directory. No symlink privilege is required.
            for name, visited, refusal in (("Resources", False, "is a link to a folder"),
                                           ("Resources", True, None),
                                           (".env", True, "is a directory")):
                alias = project / name
                alias.mkdir(exist_ok=True)
                listing = [(str(project), [], [name])]
                if visited:
                    listing.append((str(target), [], []))
                with self.subTest(name=name, visited=visited), patch.object(os, "walk", return_value=listing), \
                        patch.object(secretsources, "is_link", lambda path: Path(path) == alias), \
                        patch.object(Path, "resolve", return_value=target):
                    if refusal:
                        with self.assertRaisesRegex(secretsources.Fail, refusal):
                            secretsources.secret_files(project)
                    else:
                        self.assertEqual(secretsources.secret_files(project), [])

    def test_internal_location_alone_is_insufficient_and_a_visited_target_passes(self):
        # Model a directory alias without requiring Windows symlink privileges. The
        # walker reports the target only on the second run, although it exists in both.
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve()
            target = project / "real"
            target.mkdir()
            alias = project / "Alias"
            original_resolve = Path.resolve

            def resolve(path, *args, **kwargs):
                if path == alias:
                    return target
                return original_resolve(path, *args, **kwargs)

            for visited in (False, True):
                listed = []
                def walk(root, **kwargs):
                    dirs = ["Alias", "real"]
                    yield root, dirs, []
                    listed.extend(dirs)
                    if visited:
                        yield str(target), [], [".env"]

                with self.subTest(visited=visited), patch.object(secretsources.os, "walk", walk), \
                        patch.object(secretsources, "is_link", lambda path: Path(path) == alias), \
                        patch.object(Path, "resolve", resolve):
                    if visited:
                        self.assertEqual(secretsources.secret_files(project), [str(target / ".env")])
                    else:
                        with self.assertRaisesRegex(secretsources.Fail, "is a link to a folder"):
                            secretsources.secret_files(project)
                    self.assertEqual(listed, ["real"])


class BundleEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        self.project = self.work / "project"
        (self.project / ".vibe-to-engineering").mkdir(parents=True)
        self.out = self.project / ".vibe-to-engineering/evidence/check.txt"

    def run_check(self, command):
        return subprocess.run([sys.executable, "-B", str(enrolled.TOOL), "--project", str(self.project),
                               "--out", str(self.out), "--", "/bin/sh", "-c", command],
                              env=enrolled.environ(), text=True, capture_output=True)

    def assert_refused(self, reason="is a link to a folder"):
        result = self.run_check("echo bundle-check-ran")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(read_result(result.stderr),
                         {"v": 1, "wrapper": 2, "launched": False, "saved": False, "child": None})
        self.assertIn(reason, result.stderr)
        self.assertNotIn("bundle-check-ran", result.stdout)
        self.assertFalse(self.out.exists())
        return result

    def test_framework_chain_finds_only_the_real_env_and_masks_the_saved_check(self):
        framework = self.project / "release/Example.app/Contents/Frameworks/X.framework"
        resources = framework / "Versions/A/Resources"
        resources.mkdir(parents=True)
        source = resources / ".env"
        fixture_value = "sample-paper-colour-319"
        source.write_bytes(("BUNDLE_VALUE=" + fixture_value + "\n").encode("ascii"))
        (framework / "Versions/Current").symlink_to("A", target_is_directory=True)
        (framework / "Resources").symlink_to("Versions/Current/Resources", target_is_directory=True)
        self.assertEqual(secretsources.secret_files(self.project), [str(source)])
        result = self.run_check("cat release/Example.app/Contents/Frameworks/X.framework/Resources/.env")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_result(result.stderr),
                         {"v": 1, "wrapper": 0, "launched": True, "saved": True, "child": {"exit": 0}})
        for output in (result.stdout, self.out.read_text(encoding="utf-8")):
            self.assertIn("BUNDLE_VALUE=<masked BUNDLE_VALUE>", output)
            self.assertNotIn(fixture_value, output)
        self.assertNotIn(fixture_value, result.stderr)

    def test_direct_and_chained_links_to_an_outside_folder_refuse(self):
        outside = self.work / "fixture-elsewhere"
        outside.mkdir()
        hop = self.work / "second-name"
        hop.symlink_to(outside, target_is_directory=True)
        link = self.project / "Resources"
        for target in (outside, hop):
            with self.subTest(target=target.name):
                link.symlink_to(target, target_is_directory=True)
                try:
                    self.assert_refused()
                finally:
                    link.unlink()

    def test_skipped_dependency_git_and_state_targets_refuse(self):
        link = self.project / "Resources"
        for name in ("node_modules", ".git", ".vibe-to-engineering"):
            with self.subTest(name=name):
                # A .git directory at project root would affect independent Git preflight.
                target = self.project / "bundle" / name / "example"
                target.mkdir(parents=True)
                link.symlink_to(target, target_is_directory=True)
                try:
                    self.assert_refused()
                finally:
                    link.unlink()

    def test_ordinary_missing_and_looping_links_allow_the_real_check_to_run(self):
        alias = self.project / "notes.txt"
        for target in ("missing.txt", alias.name):
            with self.subTest(target=target):
                alias.symlink_to(target)
                try:
                    self.out = self.out.with_name("check-" + target + ".txt")
                    result = self.run_check("echo bundle-check-ran")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(read_result(result.stderr),
                                     {"v": 1, "wrapper": 0, "launched": True, "saved": True, "child": {"exit": 0}})
                    self.assertIn("bundle-check-ran", result.stdout)
                    self.assertIn("bundle-check-ran", self.out.read_text(encoding="utf-8"))
                finally:
                    alias.unlink()

    def test_secret_named_missing_and_looping_links_refuse_before_launch(self):
        alias = self.project / ".env"
        for target in ("missing.env", alias.name):
            with self.subTest(target=target):
                alias.symlink_to(target)
                try:
                    result = self.assert_refused("values cannot be read and masked")
                    self.assertIn(alias.name, result.stderr)
                    self.assertNotIn("is a link to a folder", result.stderr)
                finally:
                    alias.unlink()

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "requires unprivileged POSIX permission checks")
    def test_ordinary_link_behind_a_locked_parent_refuses_before_launch(self):
        parent = self.work / "locked"
        target = parent / "docs"
        target.mkdir(parents=True)
        alias = self.project / "notes.txt"
        alias.symlink_to(target, target_is_directory=True)
        parent.chmod(0)
        self.addCleanup(parent.chmod, 0o700)
        with self.assertRaises(PermissionError) as lookup:
            alias.stat()
        result = self.assert_refused("link could not be checked")
        self.assertIn(lookup.exception.strerror, result.stderr)
        self.assertIn(alias.name, result.stderr)
        self.assertNotIn("is a link to a folder", result.stderr)

    def test_secret_named_folder_link_refuses_even_when_its_target_was_visited(self):
        target = self.project / "settings"
        target.mkdir()
        (self.project / ".env").symlink_to(target, target_is_directory=True)
        self.assert_refused("is a directory; its values cannot be masked")
