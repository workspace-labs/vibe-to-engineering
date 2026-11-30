"""Synthetic saved-file reader tests. CLI tests exercise the supported runtime."""
import codecs
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
import checkpoint
from plan_changes import PlanError
import plan_file_reader
from private_names import NameMap
import read_source
import read_source_files as files


class ReaderOutput(unittest.TestCase):
    def test_fixed_width_regex_and_generic_parse_refusals(self):
        ok = read_source.matcher(r"^r[ae]d$|blue\.", True)
        self.assertTrue(ok("red"))
        self.assertTrue(ok("blue."))
        self.assertFalse(ok("redder"))
        for pattern in ("(.*)+", "(?=x)", "x{9999}", "[", r"\1", "x" * 129):
            with self.subTest(pattern=pattern), self.assertRaises(files.SourceError) as caught:
                read_source.matcher(pattern, True)
            self.assertNotIn(pattern, str(caught.exception))
        guessed = "guess-" + "unit"
        with self.assertRaises(files.SourceError) as caught:
            read_source.parser().parse_args(["search", "needle", "--context", guessed])
        self.assertNotIn(guessed, str(caught.exception))

    def test_overlapping_ranges_limits_and_physical_records(self):
        self.assertEqual(read_source.selected_lines(["4,1-3", "2-4"], 6), [1,2,3,4])
        for spec in ("0", "-1", "3-2", "1-99999999", "1,"*100+"1"):
            with self.assertRaises(files.SourceError):
                read_source.selected_lines([spec], 3)
        for raw in (codecs.BOM_UTF16_LE + "a\rb\r\nc\n".encode("utf-16-le"), b"a\nb\nc"):
            body, reason = files.decode(raw)
            self.assertIsNone(reason)
            self.assertEqual(read_source.records(body), ["a", "b", "c"])
        self.assertEqual(read_source.records(""), [])
        self.assertEqual(read_source.records("\n"), [""])
        self.assertEqual(read_source.records("a\fb\n"), ["a\fb"])
        self.assertEqual(files.decode(b"\x80"), (None, "undecodable file"))
        self.assertEqual(files.decode(b"\x00"), (None, "binary or control-bearing file"))
        self.assertEqual(read_source.terminal("a\u202eb"), r"a\u202eb")

    def test_public_text_replaces_all_casefolded_spellings(self):
        names = NameMap({"Straße": "private-path"})
        self.assertEqual(files.public_text("STRASSE/Straße", names), "private-path/private-path")

    def test_skill_overlap_refused_before_any_inventory_or_git_query(self):
        import plan_trees
        with patch.object(files, "admit_project", side_effect=AssertionError("reader admission")), \
                patch.object(plan_trees, "admit_project", side_effect=AssertionError("plan admission")), \
                patch.object(checkpoint, "git", side_effect=AssertionError("Git invoked")):
            for project in (files.SKILL, files.SKILL/"scripts", files.SKILL.parent):
                with self.subTest(folder=project.name):
                    with self.assertRaisesRegex(files.SourceError, "overlap"):
                        files.open_sources(project)
                    with self.assertRaisesRegex(files.SourceError, "overlap"):
                        plan_trees.build_plan(project, [])

    def test_read_only_inventory_matches_plain_folder_default_excludes(self):
        expected = ["/"+checkpoint.STATE_DIR+"/"] + list(checkpoint.DEFAULT_EXCLUDES)
        self.assertEqual((files.EMPTY_VIEW/"info/exclude").read_text().splitlines(), expected)


@unittest.skipUnless(sys.platform == "darwin", "native read-only project inventory uses macOS")
class ReaderFiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "project"
        self.project.mkdir()
        en = patch.dict(os.environ, {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / "cfg"),
                                     "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        en.start()
        self.addCleanup(en.stop)

    def write(self, path, data):
        target = self.project / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def cli(self, *args):
        return subprocess.run([sys.executable, "-IB", str(SCRIPTS/"read_source.py"), "--project",
                               str(self.project), *args], capture_output=True, text=True, timeout=20)

    def test_exclusions_proved_at_open_and_plain_inventory_makes_no_store(self):
        self.write(".gitignore", b"skip/\n")
        outside = self.home/"outside.txt"
        outside.write_bytes(b"private fixture outside")
        targets = [outside] + [self.write(name, ("fixture "+name).encode()) for name in
                    (".env", "skip/plain", "skip/.env", "node_modules/file", ".vibe-to-engineering/detail",
                     "nested/bundle.js", "private-settings.txt")]
        subprocess.run(["git", "init", "-q", str(self.project/"nested")], check=True)
        for index, target in enumerate(targets):
            os.link(target, self.project/("alias%d" % index))
        (self.project/"outside-link").symlink_to(outside)
        (self.project/"dir-link").symlink_to(self.home)
        remaining = self.write("ordinary", b"kept")
        (self.project/"customer.key").symlink_to("ordinary")
        denied = {files.identity(target.stat()) for target in targets+[remaining]}
        before = list(self.home.rglob("*"))
        opener = os.open
        def observe(path, flags, *rest, **kwargs):
            self.assertFalse(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
            fd = opener(path, flags, *rest, **kwargs)
            if files.identity(os.fstat(fd)) in denied:
                os.close(fd)
                self.fail("opened a protected file descriptor")
            return fd
        with patch.object(os, "open", observe), patch.object(tempfile, "mkdtemp", side_effect=AssertionError):
            source = files.open_sources(self.project, extra=(b"private-settings.txt",))
            for path in source.paths:
                data, reason = source.read(path)
                if path != b".gitignore":
                    self.assertIsNone(data)
                    self.assertTrue(reason)
            for path in (b"skip/plain",b"node_modules/file",b".vibe-to-engineering/detail",b"nested/bundle.js",
                         b"dir-link/outside.txt", b"../outside.txt"):
                self.assertIsNone(source.read(path)[0])
            source.verify()
        self.assertEqual(before, list(self.home.rglob("*")))
        # The subprocess timeout bounds this regression if Git ever descends these trees.
        os.mkfifo(self.project/".vibe-to-engineering/.gitignore")
        os.mkfifo(self.project/"nested/.gitignore")
        self.assertEqual(self.cli("--protect","private-settings.txt","search","kept").returncode, 0)

    def test_masked_path_collisions_and_unknown_protection_stop_before_content(self):
        prefix = "gh" + "p_"
        labels = [prefix + letter * 24 + ".js" for letter in ("a", "b")]
        for label in labels:
            self.write(label, b"otherwise readable")
        for argv in (["show", "<hidden value>.js"], ["search", "readable"],
                     ["--protect", "misspelled", "search", "readable"]):
            result = self.cli(*argv)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(result.stdout)
            self.assertFalse(any(n in result.stderr for n in labels))
            self.assertNotIn("otherwise readable", result.stderr)
            self.assertIn("public", result.stderr)
        source = files.open_sources(self.project, NameMap(dict(zip(labels, ["private-one", "private-two"]))))
        self.assertEqual({source.label(p) for p in source.paths}, {"private-one", "private-two"})

    def test_git_index_alias_and_protected_ignore_rule(self):
        subprocess.run(["git","init","-q",str(self.project)], check=True)
        self.write(".env", b"synthetic same data")
        self.write("work.txt", b"synthetic same data")
        subprocess.run(["git","add","."], cwd=self.project, check=True)
        with patch.object(plan_file_reader.ProjectReader, "read", side_effect=AssertionError):
            source = files.open_sources(self.project)
            self.assertEqual(source.read(b"work.txt"), (None, "protected index object"))
        backed = self.write(".vibe-to-engineering/detail", b"fixture")
        os.link(backed, self.project/".gitignore")
        with self.assertRaises(PlanError):
            files.open_sources(self.project)
        (self.project/".gitignore").unlink()
        conf = self.write("owner.list", b"ignore.txt\n")
        os.link(conf, self.project/".gitignore")
        with patch.object(checkpoint, "survey", side_effect=AssertionError), self.assertRaises(PlanError):
            files.open_sources(self.project, extra=(b"owner.list",))

    def test_change_during_read_and_replacement_before_read_abort_all_output(self):
        import contextlib, io
        first = self.write("a", b"previous row")
        self.write("b", b"second row")
        original = plan_file_reader.ProjectReader.read
        def changed(reader, path, limit=None):
            result = original(reader, path, limit)
            if path == b"b":
                first.write_bytes(b"bad new value")
            return result
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(plan_file_reader.ProjectReader, "read", changed), contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(read_source.main(["--project", str(self.project), "search", "row"]), 1)
        self.assertFalse(stdout.getvalue())
        self.assertIn("changed", stderr.getvalue())
        self.assertNotIn("bad new value", stderr.getvalue())
        source = files.open_sources(self.project)
        raw_open = os.fdopen
        class ChangedStream:
            def __init__(self, stream):
                self.stream = stream
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.stream.close()
            def read(self, size):
                self_outer.assertEqual(size, len(b"bad new value")+1)
                result = self.stream.read(size)
                first.write_bytes(b"changed while open")
                return result
        self_outer = self
        with patch.object(os, "fdopen", lambda *a, **k: ChangedStream(raw_open(*a, **k))), self.assertRaises(PlanError):
            source.read(b"a")
        source = files.open_sources(self.project)
        first.rename(self.home/"moved")
        first.write_bytes(b"replacement")
        with self.assertRaises(PlanError):
            source.read(b"a")

    def test_show_search_context_masks_bounds_and_mapped_names(self):
        names = self.home/"map.json"
        names.write_text('{"Fictional":"private-1"}', encoding="utf-8")
        hidden = "unseen" + "seed"
        buf = ('// Fictional\r\nconst apiKey = "'+hidden+'";\r\n// ordinary match\r\n').encode("utf-16")
        self.write("Fictional/app.js", buf)
        for argv in (["show","private-1/app.js"], ["show","private-1/app.js","--lines","2"],
                     ["search","ordinary","--context","1"], ["search",hidden[:4],"--regex"]):
            proc = self.cli("--name-map", str(names), *argv)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("Fictional", proc.stdout+proc.stderr)
            self.assertNotIn(hidden[:4], proc.stdout+proc.stderr)
            if argv[-1] == "--regex":
                self.assertIn("0 matching lines", proc.stdout)
            else:
                self.assertIn("private-1/app.js:2",proc.stdout)
                self.assertIn("<hidden value>", proc.stdout)
        self.write("hundreds.txt", (b"match\n"*450))
        self.write("size.txt", b"x"*(files.MAX_FILE_BYTES+1))
        self.write("binary", b"\x00")
        self.write("latin", b"\xff")
        self.write("control", b"abc\x0cdef")
        self.write("wide", b"."*1700)
        shown = self.cli("show","hundreds.txt").stdout
        self.assertIn("52 source lines and 0 file notices omitted from hundreds.txt:399 through hundreds.txt:450",shown)
        self.assertEqual(len(shown.splitlines()), 400)
        search = self.cli("search","match","--glob","*.txt")
        self.assertIn("53 matching/context lines omitted",search.stdout)
        self.assertIn("from hundreds.txt:398 through size.txt (file notice)",search.stdout)
        self.assertIn("900 masked-text characters omitted",self.cli("show","wide").stdout)
        self.assertIn(r"\x0c",self.cli("show","control").stdout)
        for path, expected in (("binary","binary"),("latin","undecodable"),("size.txt","exceeds")):
            proc = self.cli("show",path)
            self.assertEqual(proc.returncode, 1)
            self.assertFalse(proc.stdout)
            self.assertIn(path+": "+expected, proc.stderr.replace("file exceeds","exceeds"))
        for n in range(130):
            self.write("only/%03d.txt" % n, b"here")
        result = self.cli("search","here","--folder","only","--glob","*.txt")
        self.assertIn("130 saved files selected; 130 searched",result.stdout)
        self.assertIn("only/129.txt:1  here",result.stdout)
        for raw in ("[a&&b]", "([A-Z]+)+", "x{123456}"):
            proc = self.cli("search", raw, "--regex")
            self.assertEqual(proc.returncode, 1)
            self.assertNotIn(raw, proc.stdout+proc.stderr)
        proc = self.cli("search", "here", "--glob", "a*"*9)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("one star", proc.stderr)
