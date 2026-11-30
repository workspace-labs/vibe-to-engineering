"""Feed every hand-labelled masking case through the reader's real storage and display paths."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import re
import sys
import tempfile
import unittest

from test_source_mask import hidden_cases
from support import ROOT

SCRIPTS = ROOT / "skills/vibe-to-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
import read_source
from private_names import NameMap
from read_source_files import open_sources


class SourceOutputs(unittest.TestCase):
    def test_file_slices_search_errors_and_public_names_for_each_fixture(self):
        cases = hidden_cases()
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder).resolve()
            src = project / "internal-folder"
            src.mkdir()
            for i, (filename, original, _, _) in enumerate(cases):
                (src / ("%03d-%s" % (i, filename))).write_bytes(original.encode("utf-8"))
            parser = read_source.parser()
            for names, prefix in [(None, "internal-folder"), (NameMap({"internal-folder": "private-folder"}), "private-folder")]:
                files = open_sources(project, names)
                for i, (filename, _, expected, private) in enumerate(cases):
                    path = "%s/%03d-%s" % (prefix, i, filename)
                    lines = read_source.records(expected.replace("\r\n", "\n").replace("\r", "\n"))
                    def render(*arguments):
                        args = parser.parse_args(arguments)
                        out = io.StringIO()
                        with redirect_stdout(out), redirect_stderr(out):
                            body, code = read_source.render(files, args)
                        self.assertEqual(code, 0)
                        self.assertEqual(out.getvalue(), "")
                        return body
                    with self.subTest(fixture=i, public=bool(names)):
                        views = [render("show", path)]
                        for start in range(1, len(lines) + 1):
                            for end in range(start, len(lines) + 1):
                                view = render("show", path, "--lines", "%d-%d" % (start, end))
                                for n in range(start, end+1):
                                    self.assertIn("%s:%d  %s\n" % (path,n,read_source.terminal(lines[n-1])),view)
                                views.append(view)
                        views.append(render("search", "hidden", "--context", "3", "--glob", path))
                        # Four-character pieces must be absent in display text. Pick a real private
                        # prefix and a suffix separately for literal and regex inference attempts.
                        for value in private:
                            for piece in (value[:4], value[-4:]):
                                if len(piece) < 4 or piece in expected:
                                    continue
                                for query in (["search", piece], ["search", re.escape(piece), "--regex"]):
                                    result = render(*query, "--glob", path, "--context", "3")
                                    self.assertIn("0 matching lines;", result)
                                    views.append(result)
                        for value in private:
                            for j in range(len(value)-3):
                                piece = value[j:j+4]
                                if piece not in expected and piece not in path:
                                    self.assertTrue(all(piece not in v for v in views),
                                                    "private fragment in display for fixture %d" % i)
                        out = io.StringIO()
                        with redirect_stdout(out), redirect_stderr(out):
                            self.assertEqual(read_source.main(["--project", str(project), "show", path,
                                                               "--bad-option", private[0]]), 1)
                        self.assertNotIn(private[0], out.getvalue())
                files.verify()
