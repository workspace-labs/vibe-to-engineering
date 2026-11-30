"""Keep line citations together in the two reading-report tables without changing other plan markup."""
from bisect import bisect_right
from html import unescape
from html.parser import HTMLParser
import re
from typing import NamedTuple, Optional

from treeview import html_text

RANGE = r"[0-9]+(?:\s*[-–]\s*[0-9]+)?"
CITED = re.compile(r":" + RANGE + r"(?:\s*,\s*" + RANGE + r")*")
NUMBER = re.compile(r":?" + RANGE)
TABLE_SECTIONS = {"important-files", "outside-structure"}


def number_groups(text):
    for citation in CITED.finditer(text):
        yield from NUMBER.finditer(text, citation.start(), citation.end())


def span(text):
    return '<span class="line-part">' + html_text(text) + '</span>'


def citation_html(text):
    """Escape project text; the colon stays with its first range, and the list can wrap between ranges."""
    parts = []
    end = 0
    for number in number_groups(text):
        parts.extend((html_text(text[end:number.start()]), span(number[0])))
        end = number.end()
    parts.append(html_text(text[end:]))
    return "".join(parts)


class TextRun(NamedTuple):
    text: str
    start: int
    end: int
    wrap: Optional[int]


def number_edits(runs):
    """Map offsets in visible text back to source text nodes. Leave every intervening HTML tag in place."""
    starts = []
    length = 0
    for run in runs:
        starts.append(length)
        length += len(run.text)
    for number in number_groups("".join(r.text for r in runs)):
        first = bisect_right(starts, number.start()) - 1
        last = bisect_right(starts, number.end() - 1) - 1
        if runs[first].wrap is not None and all(r.wrap == runs[first].wrap for r in runs[first:last + 1]):
            continue  # The complete group already sits inside one unbreakable span.
        for i in range(first, last + 1):
            run = runs[i]
            left = max(0, number.start() - starts[i])
            right = min(len(run.text), number.end() - starts[i])
            if len(run.text) == run.end - run.start:
                start, end = run.start + left, run.start + right
            else:
                # A character reference encoding citation punctuation is one source token.
                start, end = run.start, run.end
            yield start, end, span(number[0]) if i == first else ""


class ReadingTableCitations(HTMLParser):
    def __init__(self, document):
        super().__init__(convert_charrefs=False)
        self.source = document
        self.lines = [0] + [m.end() for m in re.finditer("\n", document)]
        self.inside = False
        self.runs = None
        self.spans = []
        self.edits = []
        self.feed(document)
        self.close()

    def source_index(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def finish_runs(self):
        self.edits.extend(number_edits(self.runs))
        self.runs = []

    def handle_starttag(self, tag, attrs):
        if tag == "section":
            self.inside = dict(attrs).get("id") in TABLE_SECTIONS
        if self.inside and tag == "td":
            self.runs, self.spans = [], []
        elif self.runs is not None:
            if tag == "span":
                wrapped = "line-part" in (dict(attrs).get("class") or "").split()
                surrounding = self.spans[-1] if self.spans else None
                self.spans.append(self.source_index() if wrapped else surrounding)
            elif tag in ("br", "img", "hr"):
                self.finish_runs()

    def handle_endtag(self, tag):
        if self.runs is not None:
            if tag == "td":
                self.finish_runs()
                self.runs = None
            elif tag == "span" and self.spans:
                self.spans.pop()
        if tag == "section":
            self.inside = False

    def add_text(self, visible, size):
        if self.runs is not None and visible:
            start = self.source_index()
            self.runs.append(TextRun(visible, start, start + size, self.spans[-1] if self.spans else None))

    def handle_data(self, data):
        self.add_text(data, len(data))

    def handle_entityref(self, name):
        if self.runs is not None:
            raw = "&" + name
            if self.source.startswith(";", self.source_index() + len(raw)):
                raw += ";"
            self.add_text(unescape(raw), len(raw))

    def handle_charref(self, name):
        self.handle_entityref("#" + name)


def print_citations(document):
    """Format a validated current form for display or printing. The operation is idempotent."""
    result = []
    previous = 0
    for start, end, replacement in ReadingTableCitations(document).edits:
        result.extend((document[previous:start], replacement))
        previous = end
    result.append(document[previous:])
    return "".join(result)
