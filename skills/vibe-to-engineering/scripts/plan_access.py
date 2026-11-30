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
LEGACY_FILE_LINE = re.compile(r"(?:^|[\s(`])(?:[^/\s():`]+/)*[^/\s():`]+:[1-9][0-9]*(?=$|[\s.,;)`])")
GUIDE = ("A way in is how someone reaches data or starts an action. "
         "Check found means the code checks who is allowed to use that way in. "
         "No check found means we did not find the needed check, even if we found a login check. "
         "Could not confirm means we need more information to tell.")
ROOT_FILES = {"Dockerfile", "Containerfile", "Makefile", "Rakefile", "Gemfile", "Procfile",
              "Jenkinsfile", "LICENSE", "README"}
WEB_ADDRESS = re.compile(r"(?<![\w.+-])(?:[\w.+-]+://|www\.)\S+", re.I)
LINE = re.compile(r"([0-9]+)(?:\s*[-–]\s*([0-9]+))?")
NEXT_LINE = re.compile(r"\s*,\s*(?=[0-9+–-])")
VOID = {"col", "br"}


def is_file_path(before_colon):
    # Prose can introduce a path. Spaces and routing punctuation can also be part of a name.
    path = re.split(r"[^\w./@$+~()\[\]{}<>\\ -]+", before_colon)[-1].strip()
    if not path or "\\" in path or re.search(r"(?:^|[\s(])(?:/|~/|\.\./)", path):
        return False
    parts = path.split("/")
    if len(parts) > 1:
        return all(part and part.strip() == part and part != ".." for part in parts)
    name = path.split()[-1].lstrip("([{<")
    if name in ROOT_FILES:
        return True
    return "." in name and bool(name.rsplit(".", 1)[1]) and not re.fullmatch(r"[0-9.]+", name)


def has_line_numbers(after_colon):
    pos = 0
    while True:
        match = LINE.match(after_colon, pos)
        if not match:
            return False
        start = match[1].lstrip("0")
        end = match[2].lstrip("0") if match[2] else start
        # Compare decimal strings so an unusually long line number needs no integer conversion.
        if not start or (len(end), end) < (len(start), start):
            return False
        pos = match.end()
        another = NEXT_LINE.match(after_colon, pos)
        if not another:
            rest = after_colon[pos:]
            if rest.lstrip().startswith(("-", "–")) or re.match(r"(?:\.[0-9]|\s*,\s*,)", rest):
                return False
            return not rest or rest[0].isspace() or rest[0] in ".,;)`]}>”’»'\""
        pos = another.end()


def has_citation(cell):
    # Split once. Each candidate consumes only the text between adjacent colons.
    fields = WEB_ADDRESS.sub("|", cell).split(":")
    for index in range(1, len(fields)):
        after = fields[index] + (":" if index + 1 < len(fields) else "")
        if has_line_numbers(after) and is_file_path(fields[index - 1]):
            return True
    return False


def is_current_form(attrs):
    return bool({"v2e-plan-2", "v2e-plan-3"}.intersection((attrs.get("class") or "").split()))


class AccessSection(HTMLParser):
    """Collect just the marked form. Legacy documents need no particular HTML structure."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.required = False
        self.guided = False
        self.form = None
        self.builder = None
        self.tags = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html" and is_current_form(attrs):
            self.required = True
            self.guided = "v2e-plan-3" in attrs["class"].split()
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


def check_rows(table, citation):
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
        if result == "Check found" and not all(citation(cells[i]) for i in (1, 3)):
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
    introduction = [heading[0], coverage[0]]
    if parser.guided:
        guide = section.findall("p[@id='access-guide']")
        if len(guide) != 1 or wording(guide[0]) != GUIDE:
            raise ValueError("access section needs the explanation of the way in and the three results")
        introduction.append(guide[0])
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
        check_rows(tables[0], has_citation if parser.guided else LEGACY_FILE_LINE.search)
    body = (exceptions or tables)[0]
    if (list(section) != introduction + [body, fixed[0]]
            or (section.text or "").strip() or any((child.tail or "").strip() for child in section)):
        raise ValueError("access section needs its introduction, one result block and fixed sentence in order")
