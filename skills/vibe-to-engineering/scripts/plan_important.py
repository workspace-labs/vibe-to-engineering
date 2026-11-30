"""Generate and check the current plan's reading record against separately supplied program rows."""
import re

from plan_access import has_citation
from plan_sections import Sections, wording
from treeview import html_text

COVERAGE = "Important files we checked"
PROBLEMS = "Problems outside the structure"
GUIDE = ("These files may control who can use the project, what it saves or what it does. "
         "Being listed does not mean there is a problem. Opened means the agent says it read the lines. "
         "In full covers every measured line. The program cannot prove the agent read or understood them, "
         "and the list cannot include every important file.")
SCOPE = ("These observations are outside the structure. They do not count towards the verdict or authorize "
         "repairs during a structural phase. For permissions, see “Who can open what?” and its numbered rows.")
KEY_GUIDE = ("The code cannot prove whether a key is real or fake. Removing it does not undo exposure. "
             "If it could be real, it must be replaced.")
READ_HEAD = ("File", "Area", "Why check it", "Lines opened", "What we found or why we stopped")
PROBLEM_HEAD = ("What is wrong", "What could happen", "File and line", "How sure we are", "Next step")
RANGES = re.compile(r"([0-9]{1,12})(?:\s*[-–]\s*([0-9]{1,12}))?")
NONE = "None found in the files we opened. Not read: {}."
SNAP_SUFFIX = ".important-files.json"


def totals(listed, full, part, unread, added=0):
    def count(n):
        return format(n, ",d") if isinstance(n, int) else n
    return ("Listed: {}. Opened in full: {}. Opened in part: {}. Not read: {}. Added: {}."
            .format(*map(count, (listed, full, part, unread, added))))


def cells(values, tag):
    return "".join("<{0}>{1}</{0}>".format(tag, html_text(val)) for val in values)


def problems_table(entries):
    rows = ['<tr%s>%s</tr>' % (' class="key"' if key else "", cells(values, "td"))
            for *values, key in entries]
    return "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
        cells(PROBLEM_HEAD, "th"), "\n".join(rows))


def key_notice(entries):
    body = ""
    if entries:
        items = ["<li><b>%s</b> · %s · Reaches users: %s</li>" %
                 tuple(map(html_text, (cite, name, reach))) for cite, name, reach in entries]
        body = "<h3>Possible keys</h3><ul>" + "".join(items) + "</ul><p>" + KEY_GUIDE + "</p>"
    return '<div id="key-notice">' + body + '</div>'


def populate(template, rows):
    body = []
    added = 0
    for index, record in enumerate(rows, 1):
        extra = record["area"] == "Added"
        added += int(extra)
        body.append('<tr%s>%s<td>{{IMPORTANT_LINES_%d}}</td><td>{{IMPORTANT_RESULT_%d}}</td></tr>' %
                    (' class="added"' if extra else "", cells([record[k] for k in ("path", "area", "reason")], "td"),
                     index, index))
    summary = totals(len(rows) - added, "{{IMPORTANT_FULL}}", "{{IMPORTANT_PART}}", "{{IMPORTANT_UNREAD}}", added)
    return template.replace("{{IMPORTANT_TOTALS}}", summary).replace("{{IMPORTANT_ROWS}}", "\n".join(body))


def section_parts(section, tags, title, guide):
    parts = list(section)
    if (tuple(node.tag for node in parts) != tags or wording(parts[0]) != title or wording(parts[-2]) != guide
            or (section.text or "").strip() or any((node.tail or "").strip() for node in parts)):
        raise ValueError("missing or changed heading, counts, explanation or result in " + title)
    return parts


def body_rows(table, headings):
    if table.tag != "table" or [n.tag for n in table] != ["thead", "tbody"]:
        raise ValueError("expected one table heading and body")
    head, body = table
    if (len(head) != 1 or head[0].tag != "tr" or tuple(map(wording, head[0])) != headings
            or any(n.tag != "th" for n in head[0])):
        raise ValueError("missing or changed column headings")
    for row in body:
        if (row.tag != "tr" or len(row) != len(headings) or any(n.tag != "td" or not wording(n) for n in row)
                or row.findall(".//table")):
            raise ValueError("each row needs all its nonempty cells")
    return list(body)


def read_status(citation, path, maximum):
    if citation == "Not read":
        return "unread"
    # Paths may contain colons, digits, spaces or punctuation. Match the independently generated path first.
    source = citation[2:] if citation.startswith("./") else citation
    if not source.startswith(path + ":") or not has_citation(citation) or maximum is None:
        raise ValueError("lines opened need a file:line citation for this measured path, or Not read")
    intervals = []
    for group in source[len(path) + 1:].split(","):
        match = RANGES.fullmatch(group.strip())
        if not match:
            raise ValueError("unknown read status or invalid citation")
        start, end = int(match[1]), int(match[2] or match[1])
        if not 1 <= start <= end <= maximum:
            raise ValueError("lines opened are outside the measured file")
        intervals.append((start, end))
    last = 0
    covered = 0
    for start, end in sorted(intervals):
        covered += max(0, end - max(last, start - 1))
        last = max(last, end)
    return "full" if covered == maximum else "part"


def added_paths(document):
    parser = Sections(document, {"important-files"})
    if not parser.current:
        return None
    if "important-files" not in parser.forms:
        raise ValueError("missing important files section")
    return ["".join(row[0].itertext()) for row in parser.forms["important-files"].findall("./table/tbody/tr")
            if row.get("class") == "added" and len(row)]


def check_coverage(section, expected):
    _, summary, _, table = section_parts(section, ("h2", "p", "p", "table"), COVERAGE, GUIDE)
    rows = body_rows(table, READ_HEAD)
    if len(rows) != len(expected):
        raise ValueError("important file count differs from the program list")
    counts = dict(full=0, part=0, unread=0)
    added = 0
    seen = set()
    for row, record in zip(rows, expected):
        path = record["path"]
        if path in seen or ["".join(node.itertext()) for node in row[:3]] != [record[k] for k in ("path", "area", "reason")]:
            raise ValueError("repeated, changed or missing program-listed file or reason")
        seen.add(path)
        extra = record["area"] == "Added"
        if row.get("class", "") != ("added" if extra else ""):
            raise ValueError("added files must be marked Added and follow the program list")
        added += int(extra)
        status = read_status("".join(row[3].itertext()), path, record["lines"])
        counts[status] += 1
    if wording(summary) != totals(len(expected) - added, counts["full"], counts["part"], counts["unread"], added):
        raise ValueError("coverage totals must match the program list and lines opened")
    return counts["unread"]


def check_notice(summary, key_locations):
    notices = summary.findall("div[@id='key-notice']")
    if len(notices) != 1 or list(summary).index(notices[0]) > 3:
        raise ValueError("the possible key notice belongs near the top of the first page")
    notice = notices[0]
    if not key_locations:
        if len(notice) or wording(notice):
            raise ValueError("possible keys on the cover need matching problem rows")
        return
    if (tuple(n.tag for n in notice) != ("h3", "ul", "p") or wording(notice[0]) != "Possible keys"
            or wording(notice[2]) != KEY_GUIDE or len(notice[1]) != len(key_locations)):
        raise ValueError("the cover needs a notice for each possible key and its fixed explanation")
    for item, location in zip(notice[1], key_locations):
        fields = wording(item).split(" · ")
        if (item.tag != "li" or len(fields) != 3 or fields[0] != location or not fields[1]
                or fields[2] not in ("Reaches users: Yes", "Reaches users: No", "Reaches users: Unknown")):
            raise ValueError("each possible key needs its file:line, name and reach on the cover")


def check_important_form(document, expected):
    parser = Sections(document, {"important-files", "outside-structure", "summary"})
    if not parser.current:
        raise ValueError("missing current plan marker")
    if not parser.wanted.issubset(parser.forms):
        raise ValueError("missing important files, outside problems or cover section")
    unread = check_coverage(parser.forms["important-files"], expected)
    outside = parser.forms["outside-structure"]
    last = outside[-1].tag if len(outside) else ""
    _, _, result = section_parts(outside, ("h2", "p", last), PROBLEMS, SCOPE)
    key_locations = []
    if result.tag == "p":
        if result.get("id") != "outside-none" or wording(result) != NONE.format(format(unread, ",d")):
            raise ValueError("None found needs the matching not-read total")
    else:
        rows = body_rows(result, PROBLEM_HEAD)
        if not rows:
            raise ValueError("empty problems table needs the None found statement instead")
        for index, row in enumerate(rows):
            citation = wording(row[2])
            if not has_citation(citation) or wording(row[3]) not in ("Seen in the code", "Needs checking"):
                raise ValueError("each problem needs file:line and a known certainty")
            if row.get("class", "") not in ("", "key"):
                raise ValueError("unknown problem row type")
            if row.get("class") == "key":
                if index != len(key_locations):
                    raise ValueError("put possible keys first")
                key_locations.append(citation)
    check_notice(parser.forms["summary"], key_locations)
