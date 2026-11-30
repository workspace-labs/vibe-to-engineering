"""F07 output budgets and full-file search, F09 ignore-rule publication and reprint."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
import read_source


class SyntheticSources:
    names = None

    def __init__(self, entries):
        self.entries = {k.encode(): v for k, v in entries.items()}
        self.paths = sorted(self.entries)
        self.visited = []

    def label(self, path):
        return path.decode()

    def read(self, path):
        self.visited.append(path)
        return self.entries[path]

    def render(self, *argv):
        return read_source.render(self, read_source.parser().parse_args(argv))


class ReaderLimits(unittest.TestCase):
    def check_size(self, text):
        self.assertLessEqual(len(text) + 1, 32000)
        self.assertLessEqual(len(text.splitlines()), 400)

    def test_several_files_share_ranges_and_one_output_budget_in_request_order(self):
        files = SyntheticSources({"z.ts": ("first\nsecond\n" + "." * 3000 + "\n", None),
                                  "a.ts": ("one\ntwo\nthree\n", None)})
        view, rc = files.render("show", "z.ts", "a.ts", "--lines", "1,3")
        self.assertEqual(rc, 0)
        self.assertEqual(files.visited, [b"z.ts", b"a.ts"])
        self.assertIn("z.ts:1  first\nz.ts:3", view)
        self.assertIn("2200 masked-text characters omitted]\na.ts:1  one\na.ts:3  three", view)
        self.assertNotIn("second", view)
        self.check_size(view)

    def test_char_limit_counts_public_paths_controls_unicode_and_summaries(self):
        files = SyntheticSources({"public-a": (("\t" * 500 + "\n") * 20, None),
                                  "public-b": (("漢" * 790 + "\n") * 50, None)})
        for args in (["show", "public-a", "public-b"], ["search", ".", "--regex", "--context", "0"]):
            text, status = files.render(*args)
            self.assertEqual(status, 0)
            self.check_size(text)
            shown = re.findall(r"(?m)^public-([ab]):(\d+)  ", text)
            count = len(shown)
            self.assertGreater(count, 20)
            self.assertLess(count, 70)
            self.assertIn("%d source lines and 0 file notices omitted from public-b:%d through public-b:50" %
                          (70 - count, count - 20 + 1), text)
            self.assertTrue(all(row == ("a", str(n)) for n, row in enumerate(shown[:20],1)))
            self.assertNotIn("\t", text)

    def test_search_counts_every_readable_file_and_all_refusals_even_after_output_cutoff(self):
        data = {"bin%04d" % i: (None, "binary") for i in range(650)}
        data.update({"src%04d.py"%i: ("match\n",None) for i in range(5002)})
        files = SyntheticSources(data)
        text, rc = files.render("search", "match")
        self.assertEqual(rc, 0)
        self.check_size(text)
        self.assertEqual(len(files.visited), 5650)
        self.assertEqual(files.visited[-1], b"src4999.py")
        self.assertIn("5000 matching lines;", text)
        self.assertIn("5000 searched; 650 refused", text)
        self.assertIn("2 selected files unsearched", text)
        self.assertIn("src5000.py", text)
        self.assertIn("src5001.py", text)
        shown_refusals = len(re.findall("(?m)^bin[0-9]+: binary$", text))
        self.assertIn("%d file notices omitted" % (650 - shown_refusals), text)
        self.assertIn("through src4999.py:1", text)

    def test_very_long_paths_do_not_consume_unbounded_footer_space(self):
        data = {("v"*8000)+str(i): ("\n"*20,None) for i in range(4)}
        files = SyntheticSources(data)
        text, _ = files.render("show", *data)
        self.assertIn("file #1 in selection order:4", text)
        self.assertIn("file #4 in selection order:20", text)
        self.check_size(text)


@unittest.skipUnless(sys.platform == "darwin", "source inventory and publication require macOS")
class LinkedRulePublication(unittest.TestCase):
    def run_case(self, print_pdf):
        import render_pdf
        if print_pdf and not render_pdf.find_browser():
            self.skipTest("no supported browser installed")
        from planstate import PLAN
        from plan_important import SNAP_SUFFIX
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root/"app"
            project.mkdir()
            subprocess.run(["git","init","-q",str(project)],check=True)
            (project/"rules.txt").write_bytes(b"dist/\n")
            os.link(project/"rules.txt",project/".gitignore")
            (project/"main.py").write_bytes(b"print('Reading')\n")
            (project/"dist").mkdir()
            (project/"dist/omit.py").write_bytes(b"print('Never shown')\n")
            def cli(script, *args, stdin=None, project_arg=True, env=None):
                return subprocess.run([sys.executable, "-IB", str(SCRIPTS/(script+".py")),
                                       *(["--project", str(project)] if project_arg else []), *args],
                                      input=stdin, text=True, capture_output=True, timeout=45, env=env)
            source = cli("read_source", "search","Reading")
            self.assertEqual(source.returncode, 0, source.stderr)
            self.assertIn("1 matching lines;", source.stdout)
            self.assertNotIn("omit.py",source.stdout)
            inventory = cli("important_files")
            self.assertEqual(inventory.returncode, 0,inventory.stderr)
            rows = json.loads(inventory.stdout)["files"]
            self.assertEqual({row["path"] for row in rows},{".gitignore","rules.txt"})
            generated = cli("plan_trees",stdin="[]")
            self.assertEqual(generated.returncode, 0,generated.stderr)
            page = generated.stdout
            for key, val in (("ACCESS_REASON_WITH_EVIDENCE","only prints a greeting (main.py:1)."),
                             ("IMPORTANT_FULL","0"),("IMPORTANT_PART","0"),("IMPORTANT_UNREAD","2")):
                page = page.replace("{{"+key+"}}", val)
            page = re.sub(r"\{\{IMPORTANT_LINES_\d+\}\}","Not read",page)
            page = re.sub(r"\{\{IMPORTANT_RESULT_\d+\}\}","Another physical name",page)
            page = re.sub(r"\{\{[A-Z0-9_]+\}\}","Filled",page)
            published = cli("planstate","plan",stdin=page)
            self.assertEqual(published.returncode, 0,published.stderr)
            html = project/".vibe-to-engineering"/PLAN
            record = html.with_name(html.name+SNAP_SUFFIX)
            self.assertEqual(json.loads(record.read_text())["rows"],rows)
            target = root/"plan.pdf"
            env = os.environ.copy()
            if not print_pdf:
                env["V2E_BROWSER"] = str(root/"absent-browser")
            for attempt in range(2):
                printed = cli("render_pdf", str(html),str(target),project_arg=False,env=env)
                self.assertEqual(printed.returncode, 0 if print_pdf else 3, printed.stderr)
                if print_pdf:
                    self.assertTrue(target.read_bytes().startswith(b"%PDF"))

    def test_protected_alias_refusal_precedes_the_git_ignore_query(self):
        import checkpoint
        import read_source_files
        from plan_changes import PlanError
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            subprocess.run(["git", "init", "-q", str(project)], check=True)
            secret = project / ".env.local"
            secret.write_bytes(b"private fixture rule")
            os.link(secret, project / ".gitignore")
            git = checkpoint.git
            def guard(args, **kwargs):
                self.assertNotIn(args[0], ("check-ignore", "ls-files"))
                return git(args, **kwargs)
            with patch.object(checkpoint, "git", guard), self.assertRaisesRegex(PlanError, "known secret"):
                read_source_files.open_sources(project)

    def test_classification_gets_origin_lines_from_one_bounded_content_read(self):
        from read_source_files import open_sources
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            value = "synthetic" + "word"
            text = '// literal <hidden value>\nconst apiKey = "' + value + '";\n'
            (project/"settings.ts").write_text(text, encoding="utf-8")
            sources = open_sources(project)
            with patch.object(sources.reader, "read", wraps=sources.reader.read) as fetch:
                masked, reason, origins = sources.read_with_lines(b"settings.ts")
            self.assertEqual(fetch.call_count, 1)
            self.assertIsNone(reason)
            self.assertNotIn(value, masked)
            self.assertEqual(origins, (2,))

    def test_generation_publication_and_repeat_preprint_validation(self):
        self.run_case(False)

    def test_generation_publication_and_two_actual_prints(self):
        self.run_case(True)
