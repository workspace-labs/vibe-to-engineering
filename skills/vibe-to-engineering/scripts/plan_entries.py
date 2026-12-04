"""Read the phase, path, allocation and source evidence recorded in a migration plan."""
import json
import re
from typing import NamedTuple

from gitrun import Fail, git
from mapledger import phase_states
from plan_measure import current_source_identities
from plan_sections import FormCheck, PublicFormError
from project_state import STATE_DIR

PHASE_HEADING = re.compile(r"Phase ([1-9]\d*)\s*—\s*(.+)\Z")
PLAN_VERSION = re.compile(r"Plan version\s+(\S+)\Z")
NEW_FILE_EVIDENCE = re.compile(r"exact|not yet exact: .+")
LINE_COUNT = r"(?:[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+)"
OLD_RANGE = re.compile(r"(part of )?([0-9]+)[-–]([0-9]+)")
OLD_LINE_GROUP = re.compile(
    rf"(?P<source>.+?): (?P<ranges>{OLD_RANGE.pattern}(?:, {OLD_RANGE.pattern})*)(?:; |\Z)"
)


class PlanEntries(FormCheck):
    """Read version labels, phase headings and evidence from the plan form."""

    def __init__(self, plan):
        super().__init__()
        self.phases, self.paths = [], set()
        self.versions, self.new_files = set(), {}
        self.allocations = {}
        self.measurements = {}
        self.protected = []
        self.kind, self.pieces, self.badge = None, [], False
        self.path_cell = False
        self.has_new_files_table = self.in_new_files = False
        self.new_file_row = None
        self.feed(plan)
        self.close()

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "br" and self.kind == "td":
            self.pieces.append("\n")
        attrs = dict(attrs)
        if tag == "html" and "data-v2e-measurements" in attrs:
            record = json.loads(attrs["data-v2e-measurements"])
            if (not isinstance(record, dict) or not isinstance(record.get("files"), dict)
                    or not isinstance(record.get("protected"), list)
                    or not all(isinstance(path, str) for path in record["protected"])):
                raise Fail("the plan needs its original file measurements; measure and present it again")
            self.measurements, self.protected = record["files"], record["protected"]
        classes = (attrs.get("class") or "").split()
        if tag == "table" and attrs.get("id") == "new-files":
            if self.has_new_files_table:
                raise Fail("plan repeats the new-files table")
            self.has_new_files_table = self.in_new_files = True
        if tag == "tr" and self.in_new_files:
            self.new_file_row = []
        if tag == "td":
            self.path_cell = "path" in classes
        if (tag == "h3" or (tag == "td" and (self.path_cell or self.new_file_row is not None))
                or (tag in ("span", "p") and self.kind is None and "hidden" not in attrs)):
            self.kind, self.pieces = tag, []
        if self.kind == "h3" and tag == "span" and "badge" in classes:
            self.badge = True

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "tr" and self.in_new_files:
            self.finish_new_file_row()
        if tag == "table":
            self.in_new_files = False
        if tag == "span":
            self.badge = False
        if tag != self.kind:
            return
        entry = "".join(self.pieces).strip()
        if tag == "td":
            if self.path_cell:
                self.paths.add(entry)
            if self.new_file_row is not None:
                self.new_file_row.append(entry)
        elif tag == "h3":
            match = PHASE_HEADING.fullmatch(entry)
            if match:
                self.phases.append((int(match[1]), match[2]))
        else:
            match = PLAN_VERSION.fullmatch(entry)
            if match:
                self.versions.add(match[1])
        self.kind = None

    def handle_data(self, text):
        super().handle_data(text)
        if self.kind and not self.badge:
            self.pieces.append(text)

    def finish_new_file_row(self):
        row, self.new_file_row = self.new_file_row, None
        if not row:
            return  # The heading row uses th, not td.
        if len(row) != 5:
            raise Fail("each plan new-files row must have a path and four evidence cells")
        path = relative_path(row[0])
        if path in self.new_files:
            raise Fail("plan lists the new file more than once: %s" % path)
        evidence = " ".join(row[-1].split())
        if not NEW_FILE_EVIDENCE.fullmatch(evidence):
            raise Fail("invalid plan evidence for new file: %s" % path)
        first_line = row[3].split("\n", 1)[0].strip()
        allocation = re.fullmatch(rf"Phase ([1-9][0-9]*) / ({LINE_COUNT})[–-]({LINE_COUNT}) lines", first_line)
        if allocation:
            self.allocations[path] = tuple(int(value.replace(",", "")) for value in allocation.groups())
        elif self.current_form:
            exact = re.fullmatch(rf"Phase ([1-9][0-9]*) / ({LINE_COUNT}) lines?", first_line)
            if exact:
                phase, lines = int(exact[1]), int(exact[2].replace(",", ""))
                self.allocations[path] = (phase, lines, lines)
        self.new_files[path] = (row[1], evidence == "exact")


    def check_sources(self, project, names, ledger, version, fingerprint, progress=None):
        """Before the baseline or a new phase, confirm the bytes behind its still-pending ranges."""
        if not self.current_form:
            return  # Previously approved unmarked plans did not record content identities.
        progress = progress or phase_states(ledger, version, fingerprint, (n for n, _ in self.phases))
        if any(state in ("Now", "Failed") for state in progress.states.values()):
            return  # An interrupted phase can contain the changes it was approved to make.
        counts = {}
        for path, value in self.measurements.items():
            if (not isinstance(value, list) or len(value) != 2 or type(value[0]) is not int
                    or value[0] < 0 or not isinstance(value[1], str) or not re.fullmatch(r"[0-9a-f]{64}", value[1])):
                raise Fail("the plan needs its original file measurements; measure and present it again")
            counts[path] = value[0]
        affected = {}
        for destination, (old_lines, _) in self.new_files.items():
            if old_lines == "none":
                continue
            if destination not in self.allocations:
                raise Fail("the plan is missing a phase for " + destination)
            number = self.allocations[destination][0]
            if number not in progress.states:
                raise Fail("the plan names an unknown phase for " + destination)
            if progress.states[number] != "Waiting":
                continue
            for link in parse_old_lines(old_lines, counts, destination):
                description = "Phase %d, %s (lines %d–%d)" % (number, destination, link.start, link.end)
                affected.setdefault(link.source, []).append(description)
        if affected:
            actual = current_source_identities(project, affected, self.protected, names)
            differences = [path + " → " + ", ".join(rows) for path, rows in affected.items()
                           if actual.get(path) != tuple(self.measurements[path])]
            if differences:
                message = ("Your files changed after this plan was measured. Check the affected lines, "
                           "show the revised plan and ask for approval again: " + "; ".join(differences))
                if names:
                    names.check_text(message)
                raise PublicFormError(message)


def relative_path(value):
    value = required_text(value, "file path")
    pieces = value.split("/")
    if (any(piece.casefold() in ("", ".", "..", ".git") for piece in pieces)
            or "\\" in value or re.match(r"^[A-Za-z]:", value)):
        raise Fail("map file paths must be relative to the project")
    if pieces[0].casefold() == STATE_DIR and not (len(pieces) > 2 and pieces[1] == "checks"):
        raise Fail("only planned checks may be mapped inside the state folder")
    return value


def required_text(value, name):
    if not isinstance(value, str) or not value.strip() or any(not ch.isprintable() for ch in value):
        raise Fail("%s must be nonempty printable text" % name)
    return value


class SourceRange(NamedTuple):
    source: str
    start: int
    end: int
    exact: bool

    def overlaps(self, other):
        return self.source == other.source and self.start <= other.end and other.start <= self.end


def parse_old_lines(cell, sources, path):
    ranges = []
    position = 0
    while True:
        group = OLD_LINE_GROUP.match(cell, position)
        if not group:
            raise Fail("invalid old-lines format for %s" % path)
        source = group["source"]
        if source not in sources:
            raise Fail("old-lines cell names unlisted source %s for %s" % (source, path))
        for match in OLD_RANGE.finditer(group["ranges"]):
            start, end = int(match[2]), int(match[3])
            if not 1 <= start <= end <= sources[source]:
                raise Fail("old-lines range %s is outside source %s for %s" % (match[0], source, path))
            ranges.append(SourceRange(source, start, end, match[1] is None))
        position = group.end()
        if position == len(cell):
            return ranges


def plan_fingerprint(project, data):
    return git(["hash-object", "--no-filters", "--stdin"], cwd=project, stdin=data).stdout.decode("ascii").strip()
