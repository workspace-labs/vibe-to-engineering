"""Print regression checks for the two current reading-report tables."""
import contextlib
import io
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock
from urllib.parse import urlsplit
from urllib.request import url2pathname

from test_plan_important import KEY, OTHER, RECORDS, completed
from plan_important import SNAP_SUFFIX, check_important_form, key_notice, problems_table
from plan_manifest import manifest_bytes
from plan_access import check_access_form
import render_pdf


class PlanPrintFix1(unittest.TestCase):
    def setUp(self):
        self.page = completed(RECORDS, ["app/main.ts:1-3, 5", "app/rules.sql:1–8", "Not read"], 1, 1, 1)
        self.page = self.page.replace('<p id="outside-none">None found in the files we opened. Not read: 1.</p>',
                                      problems_table([KEY, OTHER]))
        self.page = self.page.replace('<div id="key-notice"></div>', key_notice([(KEY[2], "EXAMPLE", "Yes")]))

    def test_inline_styles_refused_on_sections_ancestors_and_descendants(self):
        cases = [
            ('id="important-files"', 'style="display:none" id="important-files"'),
            ('id="outside-structure"', 'style="opacity:0" id="outside-structure"'),
            ('id="key-notice"', 'id="key-notice" STYLE="font-size:0"'),
            ('id="summary"', 'style="color:white" id="summary"'),
            ('<body>', '<body style="visibility:hidden">'),
            ('<html lang="en"', '<html style="" lang="en"'),
            ('<td>Time ran out</td>', '<td><b style="color:white">Time ran out</b></td>'),
            ('<li><b>app/main.ts:1', '<li><b style="visibility:hidden">app/main.ts:1'),
            ('<th>How sure we are</th>', '<th style="opacity:0">How sure we are</th>'),
            ('id="important-totals"', 'style id="important-totals"'),
        ]
        def check(page):
            with self.assertRaisesRegex(ValueError, "inline style"):
                check_important_form(page, RECORDS)
        for old, new in cases:
            with self.subTest(mark=old):
                self.assertIn(old, self.page)
                check(self.page.replace(old, new))
        start = '<section class="sheet" id="important-files">'
        check(self.page.replace(start, '<article style="display:none"><div>' + start)
              .replace('<section class="sheet" id="outside-structure">', '</div></article><section class="sheet" id="outside-structure">'))

        check(self.page.replace(start, '<article style="display:none"/>' + start)
              .replace('<section class="sheet" id="outside-structure">', '</article><section class="sheet" id="outside-structure">'))
        # Check the actual print entry point, before it looks up a browser.
        with tempfile.TemporaryDirectory() as root:
            project = Path(root).resolve()
            source = project / "plan.html"
            source.write_bytes(self.page.replace('id="important-files"',
                                                  'style="display:none" id="important-files"').encode())
            with mock.patch.object(render_pdf, "find_browser", side_effect=AssertionError("browser reached")), \
                    self.assertRaisesRegex(ValueError, "inline style"):
                render_pdf.render_plan(["render_pdf.py", str(source), str(project / "out.pdf")])

    def test_unrelated_inline_styles_and_unmarked_plans_keep_their_behavior(self):
        check_important_form(self.page.replace('id="phases"', 'id="phases" style="display:block"'), RECORDS)
        doc = self.page.replace(' class="v2e-plan-4"', '').replace('id="important-files"',
                                                                  'style="display:none" id="important-files"')
        self.assertFalse(check_access_form(doc))
        self.assertEqual(render_pdf.static_problems(doc), [])

    def test_wider_reading_columns_leave_round_one_tables_alone(self):
        css = self.page.split('<style>')[1].split('</style>')[0]
        widths = {int(n): int(w) for n, w in re.findall(
            r'#important-files th:nth-child\(([1-5])\)\s*\{\s*width:\s*([0-9]+)%;', css)}
        self.assertGreater(widths.get(1, 20), 20)
        self.assertGreater(widths.get(4, 20), 20)
        self.assertEqual(sum(widths.values()), 100)
        self.assertNotRegex(css, r'#(?:important-files|outside-structure)[^{]*\{[^}]*font-size')
        self.assertIn('tr { break-inside: avoid; }', css)
        self.assertIn('thead { display: table-header-group; }', css)

    def test_reading_table_width_and_word_wrapping(self):
        css = self.page.split('<style>')[1].split('</style>')[0]
        rules = {}
        for selectors, body in re.findall(r'([^{}]+)\{([^{}]*)\}', re.sub(r'/\*.*?\*/', '', css, flags=re.S)):
            for selector in selectors.strip().split(','):
                rules.setdefault(selector.strip(), {}).update(
                    (key.strip(), value.strip()) for key, value in re.findall(r'([\w-]+)\s*:\s*([^;]+);', body))
        for section in ('important-files', 'outside-structure'):
            for kind in ('td', 'th'):
                self.assertEqual(rules.get('#%s %s' % (section, kind), {}).get('overflow-wrap'), 'normal')
        for selector in ('#important-files td:first-child', '#important-files td:nth-child(4)',
                         '#outside-structure td:nth-child(3)'):
            self.assertEqual(rules[selector]['overflow-wrap'], 'anywhere')
        # Leave space for "permissions" at the existing type size and cell padding on portrait A4.
        self.assertGreaterEqual(int(rules['#important-files th:nth-child(2)']['width'].rstrip('%')), 15)

    def test_print_copy_keeps_each_cited_range_together_and_prepared_html_identical(self):
        with tempfile.TemporaryDirectory() as root:
            project = Path(root).resolve()
            source = project / 'plan.html'
            raw = self.page.replace('app/rules.sql:1–8', '<code>app/rules.sql:</code>1&#x2013;8')
            markup = ('<b title="Bold">Read the rule</b><br /><em>See</em> '
                      '<img alt="Book" width="12" src="data:image/png;base64,QQ=="> '
                      '<code title="Keep the path">app/main.ts:2–3</code> &amp; <i>notes</i>')
            raw = raw.replace("Read the rule", markup)
            source.write_bytes(raw.encode())
            source.with_name(source.name + SNAP_SUFFIX).write_bytes(manifest_bytes(RECORDS))
            print_pages = []
            def stand_in(args, **unused):
                page = Path(url2pathname(urlsplit(args[-1]).path))
                print_pages.append(page.read_text(encoding="utf-8"))
                output = next(arg.split("=", 1)[1] for arg in args if arg.startswith("--print-to-pdf="))
                Path(output).write_bytes(b'%PDF-1.4\nfixture')
                return subprocess.CompletedProcess(args, 0, b"", b"")
            with mock.patch.object(render_pdf, "find_browser", return_value="test printer"), \
                    mock.patch.object(render_pdf.subprocess, "run", side_effect=stand_in), \
                    mock.patch.object(render_pdf, "tool_environment", return_value={}), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(render_pdf.render_plan(['render_pdf.py', str(source), str(project/'plan.pdf')]), 0)
            self.assertEqual(source.read_bytes(), raw.encode())
            printed, = print_pages
            self.assertIn(markup.replace(':2–3', '<span class="line-part">:2–3</span>'), printed)
            self.assertIn('<code>app/rules.sql', printed)
            from plan_print import print_citations
            self.assertEqual(print_citations(printed), printed)
            for text in (':2–3', ':1-3', '5', ':1–8', ':1', ':3'):
                self.assertIn('<span class="line-part">'+text+'</span>', printed)
