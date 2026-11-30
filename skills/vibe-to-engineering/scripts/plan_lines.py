"""Apply line estimates to measured files and summarize the same two inventories everywhere."""
from collections import Counter
from dataclasses import dataclass, field

from plan_changes import PlanError
from plan_measure import is_secret
from treeview import display_path, html_text


def project_lines(measured, changes):
    before = {path: (m.lines, m.lines) if m.kind == "text" else m.kind
              for path, m in measured.items()}
    after = dict(before)
    for index, row in enumerate(changes, 1):
        source_size = after.pop(row.source) if row.source is not None else None
        if row.op == "move":
            destination, = row.destinations
            after[destination] = "secret file" if is_secret(destination) else source_size
            continue
        destinations = [row.source] if row.op == "edit" else row.destinations
        for destination, estimate in zip(destinations, row.estimates):
            required = None
            if is_secret(destination):
                required = "secret file"
            elif destination == row.source and isinstance(source_size, str):
                required = source_size
            if required is not None and estimate != required:
                raise PlanError("row %d: this destination requires the label '%s'" % (index, required))
            if estimate == "secret file" and required is None:
                raise PlanError("row %d: unexpected secret file label" % index)
            after[destination] = estimate
    return before, after


def number(low, high, signed=False):
    def format_end(n):
        return format(n, "+,d" if signed and n else ",d")
    if low == high:
        return format_end(low)
    separator = " to " if signed else "–"
    return format_end(low) + separator + format_end(high)


def line_part(text):
    return '<span class="line-part">%s</span>' % html_text(text)


@dataclass
class Total:
    files: int = 0
    low: int = 0
    high: int = 0
    unmeasured: Counter = field(default_factory=Counter)

    def add(self, size):
        self.files += 1
        if isinstance(size, str):
            self.unmeasured[size] += 1
        else:
            self.low += size[0]
            self.high += size[1]

    def count(self):
        return number(self.low, self.high)

    def group_cell(self):
        labels = [f"{count:,} {kind}" for kind, count in sorted(self.unmeasured.items())]
        return self.count() + (" (" + ", ".join(labels) + ")" if labels else "")


class Side:
    """Folder keys are real byte paths. Only the direct rows partition the project."""
    def __init__(self, files, tree):
        self.files = files
        folders = {row.path.rstrip(b"/") for row in tree if row.kind == "folder"} | {b""}
        self.direct = {folder: Total() for folder in folders}
        self.inclusive = {folder: Total() for folder in folders}
        for path, size in files.items():
            folder = path.rpartition(b"/")[0]
            self.direct[folder].add(size)
            while True:
                self.inclusive[folder].add(size)
                if not folder:
                    break
                folder = folder.rpartition(b"/")[0]

    def cell(self, path, grouped):
        if grouped:
            return self.inclusive[path.rstrip(b"/")].group_cell()
        size = self.files.get(path)
        if size is None:
            return "—"
        return size if isinstance(size, str) else number(*size)

    def largest_html(self, names):
        sized = {p: size for p, size in self.files.items() if isinstance(size, tuple)}
        if not sized:
            return "No counted text files"
        max_low = max(v[0] for v in sized.values())
        max_high = max(v[1] for v in sized.values())
        candidates = sorted(display_path(p, names) for p, v in sized.items() if v[1] >= max_low)
        detail = candidates[0]
        if len(candidates) > 1:
            tied = all(lo == hi for lo, hi in sized.values() if hi >= max_low)
            detail = ("Tie" if tied else "Uncertain") + " — " + ", ".join(candidates[:2])
            if len(candidates) > 2:
                detail += f" (+{len(candidates) - 2:,} more)"
        return "%s (%s lines)" % (html_text(detail), line_part(number(max_low, max_high)))


def folder_row(label, left, right, old, new):
    """Change is the inclusive line delta, so a parent reflects changes in its children."""
    delta_low, delta_high = new.low - old.high, new.high - old.low
    if left is None:
        status = "new"
    elif right is None:
        status = "removed"
    elif delta_low > 0:
        status = "grew"
    elif delta_high < 0:
        status = "shrank"
    elif delta_low == delta_high == 0:
        status = "same"
    else:
        status = "uncertain"
    left, right = left or Total(), right or Total()
    def comparison(before, after):
        return line_part(before + " →") + " " + line_part(after)

    change = number(delta_low, delta_high, signed=True)
    low, separator, high = change.partition(" to ")
    change_html = line_part(low + " to") + " " + line_part(high) if separator else line_part(low)
    values = (comparison(f"{left.files:,}", f"{right.files:,}"), comparison(left.count(), right.count()),
              comparison(old.count(), new.count()), change_html)
    return ('<tr><td class="path">%s</td>%s<td><span class="badge %s">%s</span></td></tr>' %
            (html_text(label), "".join('<td class="num">%s</td>' % v for v in values), status, status))


def folder_rows(before, after, names):
    labels = {path: display_path(path, names) for path in before.direct.keys() | after.direct.keys()}
    def order(path):
        # treeview.layout sorts directory labels with their trailing slash.
        return tuple((part.lower() + "/", part + "/") for part in labels[path].split("/") if part), path
    rows = []
    for path in sorted(labels, key=order):
        rows.append(folder_row(labels[path] + "/" if path else ". (root)",
                               before.direct.get(path), after.direct.get(path),
                               before.inclusive.get(path, Total()), after.inclusive.get(path, Total())))
    old, new = before.inclusive[b""], after.inclusive[b""]
    rows.append(folder_row("Project total", old, new, old, new))
    return "\n".join(rows)
