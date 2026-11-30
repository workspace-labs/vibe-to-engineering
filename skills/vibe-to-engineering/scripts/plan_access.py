"""Check the owner-facing access form. This verifies structure, never authorization."""
from html.parser import HTMLParser
import re
from xml.etree.ElementTree import TreeBuilder

TITLE = "Who can open what?"
FIXED = ("This page comes from reading the code. It does not prove that the project is "
         "protected. Only a test with separate fake users on a private copy can show whether these checks work.")
HEADINGS = ("Private data or action", "Way in", "Expected access and source", "Where checked",
            "What the check proves", "Result")
RESULTS = ("Check found", "No check found", "Could not confirm")
FILE_LINE = re.compile(r"(?:^|[\s(`])(?:[^/\s():`]+/)*[^/\s():`]+:[1-9][0-9]*(?=$|[\s.,;)`])")
VOID = {"col", "br"}


def is_current_form(attrs):
    return "v2e-plan-2" in (attrs.get("class") or "").split()


class AccessSection(HTMLParser):
    """Collect just the marked form. Legacy documents need no particular HTML structure."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.required = False
        self.form = None
        self.builder = None
        self.tags = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html" and is_current_form(attrs):
            self.required = True
        if not self.required:
            return
        if tag == "section" and attrs.get("id") == "access-review":
            if self.builder is not None or self.form is not None:
                raise ValueError("duplicate access section")
            self.builder = TreeBuilder()
        if self.builder is not None:
            self.builder.start(tag, attrs)
            if tag in VOID:
                self.builder.end(tag)
            else:
                self.tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.builder is None:
            return
        if not self.tags or self.tags.pop() != tag:
            raise ValueError("mismatched markup in access section")
        self.builder.end(tag)
        if not self.tags:
            self.form = self.builder.close()
            self.builder = None

    def handle_data(self, data):
        if self.builder is not None:
            self.builder.data(data)


def wording(node):
    return " ".join("".join(node.itertext()).split())


def check_rows(table):
    headings = table.findall("./thead/tr/th")
    if tuple(map(wording, headings)) != HEADINGS:
        raise ValueError("access table needs its six column headings")
    rows = table.findall("./tbody/tr")
    if (not rows or table.findall(".//tr") != table.findall("./thead/tr") + rows
            or len(table.findall("./thead/tr")) != 1):
        raise ValueError("access table needs a heading row and completed body rows")
    other_result_seen = False
    for number, row in enumerate(rows, 1):
        cells = list(map(wording, row))
        if len(cells) != 6 or any(cell.tag != "td" for cell in row) or not all(cells):
            raise ValueError("access row %d needs six nonempty cells" % number)
        result = cells[-1]
        if result not in RESULTS:
            raise ValueError("access row %d has an unknown result" % number)
        if result == "Check found" and not all(FILE_LINE.search(cells[i]) for i in (1, 3)):
            raise ValueError("access row %d needs file:line for the way in and its check" % number)
        if result == "No check found" and other_result_seen:
            raise ValueError("put No check found rows first")
        other_result_seen |= result != "No check found"


def check_access_form(document):
    parser = AccessSection()
    parser.feed(document)
    parser.close()
    if parser.builder is not None:
        raise ValueError("unclosed access section")
    section = parser.form
    if section is None:
        if parser.required:
            raise ValueError("missing access section in the current plan form")
        return
    heading = section.findall("h2")
    coverage = section.findall("p[@id='access-coverage']")
    if len(heading) != 1 or wording(heading[0]) != TITLE or len(coverage) != 1 or not wording(coverage[0]):
        raise ValueError("access section needs its title and coverage")
    fixed = [p for p in section.findall("p") if wording(p) == FIXED]
    if len(fixed) != 1:
        raise ValueError("access section needs the fixed source-reading sentence")
    tables = section.findall(".//table")
    exceptions = [p for p in section.iter("p") if p.get("id") == "access-na"
                  or wording(p).startswith("Not applicable")]
    if len(exceptions) + len(tables) != 1:
        raise ValueError("access section needs either one table or one Not applicable reason")
    if exceptions:
        if not re.fullmatch(r"Not applicable — \S.*", wording(exceptions[0])):
            raise ValueError("Not applicable needs a reason with evidence")
    else:
        if section.find("table") is None:
            raise ValueError("the access table belongs directly in its section")
        check_rows(tables[0])
    body = (exceptions or tables)[0]
    if (list(section) != [heading[0], coverage[0], body, fixed[0]]
            or (section.text or "").strip() or any((child.tail or "").strip() for child in section)):
        raise ValueError("access section needs its heading, coverage, one result block and fixed sentence in order")
