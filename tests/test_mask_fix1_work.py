"""Ordinary and hostile work envelopes. The child reports timings/counts only."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/"skills/vibe-to-engineering/scripts"
sys.path.insert(0,str(SCRIPTS))
from source_mask import mask_source_with_lines
from source_mask_expr import TOO_COMPLEX


def ordinary():
    # Exercise the exact size transition and thousands of distinct legitimate assignments.
    for count in (250,300):
        body = "".join('export const column%03d = { key: "column name %03d", title: "Column %03d" };\n' % (i,i,i)
                       for i in range(count))
        fill = "// Entries use the column library and preserve source order.\n"
        body += (fill * (1+(150000-len(body))//len(fill)))[:150000-len(body)]
        yield "columns-%d" % count,body,0
    lines = ["const level%d = (current) => {" % i for i in range(14)]
    body = "\n".join(lines)+"\n"
    line = '  current = renderTable(current, "monthly revenue", options);\n'
    body += line * ((66000-len(body)-42)//len(line))
    yield "14-level-functions",body+"};\n"*14,0
    for secret in (False,True):
        lines, size, count = [],0,0
        while True:
            line = ('const %s%d%s = "ordinary%d";\n' %
                    ("catalog" if not secret else "app",count,"" if not secret else "Token",count))
            if size+len(line) > 256*1024:
                break
            lines.append(line)
            count += 1
            size += len(line)
        yield ("distinct-hidden" if secret else "distinct-ordinary"),"".join(lines).ljust(256*1024), count if secret else 0


def hostile(limit):
    # Different lexical/regex paths: missing terminators, nesting, dense tokens, malformed
    # config/markup, escapes, URL pieces, oversized base64 and costly fragment candidates.
    units = (
        ("letters","a"),("digits","7"),("punctuation",";"),("blank"," "),("newlines","\n"),
        ("slash","/"),("backslash","\\"),("at","@"),("colon",":"),("quote",'"'),
        ("ticks","`"),("brackets","([{"),("unbalanced",")]}"),("alternating","a=1;"),
        ("nested-bind","let v=(x=>{"),("secret-assign","token='x';"),("comment-start","/*"),
        ("regex-class","/[\\]/"),("broken-url","https://a:"),("percent","%4a"),("numeric-call","115,"),
        ("encoded-word","YWJj"),("yaml-mapping"," a: "),("yaml-pair"," - name: token\n"),("plist-open","<key>"),
        ("tag-attributes",'<a id="'),("private-open","-----BEGIN PRIVATE KEY-----\n"),
        ("commented-key","// password = a\n"),("pushes",'v.push("ab");'),("joins",'v=v+"ab";'),
        ("sql-part","INSERT INTO x (a) VALUES "),("unterminated-sql","password 'a\\"),
    )
    for name,unit in units:
        yield name,(unit*(1+limit//len(unit)))[:limit]


def probe(limit):
    rows = []
    for name, source in hostile(limit):
        start = time.monotonic()
        try:
            mask_source_with_lines(source, "probe.yml" if name.startswith("yaml") else "probe.ts")
            result = "read"
        except ValueError as exc:
            if str(exc) != TOO_COMPLEX:
                raise
            result = "refused"
        rows.append([name,result,round(time.monotonic()-start,3)])
    return rows


class MaskWork(unittest.TestCase):
    def test_large_ordinary_files_and_thousands_of_distinct_values(self):
        for name,source,hidden in ordinary():
            with self.subTest(name=name):
                shown, lines = mask_source_with_lines(source,"columns.tsx")
                self.assertEqual(shown.count("<hidden value>"),hidden)
                self.assertEqual(len(lines),hidden)
                if hidden:
                    expected = '\n'.join(line[:line.index('"')+1]+'<hidden value>";' if '"' in line else line
                                         for line in source.split('\n'))
                    self.assertEqual(shown,expected)
                else:
                    self.assertEqual(shown,source)

    def test_hostile_patterns_are_bounded(self):
        proc = subprocess.run([sys.executable,"-B",__file__,"probe","24576"],stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,timeout=30,check=True)
        rows = json.loads(proc.stdout)
        self.assertGreaterEqual(len(rows),30)
        self.assertLess(max(row[2] for row in rows),5)


if __name__ == "__main__" and sys.argv[1:2] == ["probe"]:
    print(json.dumps(probe(int(sys.argv[2]))))
