"""Measure two stored file trees for the final evidence page. Never read the working tree."""
from collections import Counter
import codecs
from fnmatch import fnmatchcase
from pathlib import Path
import re
from string import Template
from typing import NamedTuple

from gitrun import SYMLINK
from treeview import display_path, html_text, html_tree
from watched import SECRET_FILES

NON_TEXT_CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]")


class FileMeasure(NamedTuple):
    kind: str
    lines: int


def measure_text(data):
    """Count LF, CRLF and CR records, including an unterminated last record."""
    if data.startswith((codecs.BOM_UTF32_BE, codecs.BOM_UTF32_LE)):
        encoding = "utf-32"
    elif data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
        encoding = "utf-16"
    else:
        encoding = "utf-8-sig"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        return FileMeasure("binary", 0)
    # Permit horizontal tabs, line endings and form feeds in source and documents.
    if NON_TEXT_CONTROL.search(text):
        return FileMeasure("binary", 0)
    breaks = text.count("\n") + text.count("\r") - text.count("\r\n")
    return FileMeasure("text", breaks + int(bool(text) and not text.endswith(("\r", "\n"))))


def file_measures(before, after, read_blob):
    # A stored blob may also appear under an ordinary name in either checkpoint.
    # Classify all names first so no order of traversal can cause a protected read.
    protected = set()
    for tree in (before, after):
        for path, (_, oid) in tree.items():
            leaf = path.rsplit(b"/", 1)[-1].decode("utf-8", "surrogateescape").lower()
            if any(fnmatchcase(leaf, pattern) for pattern in SECRET_FILES):
                protected.add(oid)
    cache = {}

    def measure(tree):
        result = {}
        for path, (mode, oid) in tree.items():
            if oid in protected:
                entry = FileMeasure("not read", 0)
            elif mode == SYMLINK:
                entry = FileMeasure("symbolic link", 0)
            else:
                if oid not in cache:
                    cache[oid] = measure_text(read_blob(oid))
                entry = cache[oid]
            result[path] = entry
        return result

    return measure(before), measure(after)


def exact_moves(before, after):
    """Destination -> vanished source; a duplicate anywhere makes the identity ambiguous."""
    old_counts = Counter(oid for mode, oid in before.values())
    new_counts = Counter(oid for mode, oid in after.values())
    sources = {before[path][1]: path for path in before.keys() - after}
    moves = {}
    for path in after.keys() - before:
        mode, oid = after[path]
        source = sources.get(oid)
        if source is not None and old_counts[oid] == new_counts[oid] == 1:
            if (mode == SYMLINK) == (before[source][0] == SYMLINK):
                moves[path] = source
    return moves


class Counts(NamedTuple):
    files: int = 0
    lines: int = 0

    def adding(self, lines):
        return Counts(self.files + 1, self.lines + lines)


def folder_measures(files):
    """Direct-file counts, every parent folder included. Root uses the empty byte path."""
    folders, total = {b"": Counts()}, Counts()
    for path, entry in files.items():
        folder = path.rpartition(b"/")[0]
        parent = folder
        while parent not in folders:
            folders[parent] = Counts()
            parent = parent.rpartition(b"/")[0]
        folders[folder] = folders[folder].adding(entry.lines)
        total = total.adding(entry.lines)
    return folders, total


def file_detail(entry):
    if entry.kind == "text":
        return "%d %s" % (entry.lines, "line" if entry.lines == 1 else "lines")
    return entry.kind


def marked_trees(before, after, old_sizes, new_sizes, names):
    moves = exact_moves(before, after)
    marks = {}
    for path, entry in new_sizes.items():
        if path in moves:
            mark = ("moved", "→ moved from " + display_path(moves[path], names))
        elif path not in before:
            mark = ("new", "+ new")
        elif before[path] != after[path]:
            mark = ("edited", "~ edited")
        else:
            mark = ("unchanged", "unchanged")
        detail = file_detail(entry)
        if path in before and old_sizes[path] != entry:
            detail = file_detail(old_sizes[path]) + " → " + detail
        marks[path] = (mark[0], mark[1] + " · " + detail)
    tree = html_tree(after, marks, names=names) if after else "(no saved files)"
    removed = before.keys() - after - set(moves.values())
    old_marks = {path: ("removed", "✗ removed · " + file_detail(old_sizes[path])) for path in removed}
    removed_tree = html_tree(removed, old_marks, names=names) if removed else ""
    return tree, removed_tree


def folder_row(label, old, new, total=False):
    left, right = old or Counts(), new or Counts()
    delta = right.lines - left.lines
    if old is None:
        change = "new"
    elif new is None:
        change = "removed"
    elif delta > 0:
        change = "grew"
    elif delta < 0:
        change = "shrank"
    else:
        change = "same"
    cells = "".join("<td>%d</td>" % n for n in (left.files, right.files, left.lines, right.lines))
    return ('<tr%s><th>%s</th>%s<td>%s</td><td><span class="badge %s">%s</span></td></tr>'
            % (' class="total"' if total else "", html_text(label), cells,
               format(delta, "+d") if delta else "0", change, change))


def evidence_html(before, after, read_blob, baseline_label, final_label, outcome, names=None, *, scope="Folder changes and project checks in the approved plan."):
    """Build static HTML from checkpoint.tree_files mappings and the original outcome block."""
    old_sizes, new_sizes = file_measures(before, after, read_blob)
    old, old_total = folder_measures(old_sizes)
    new, new_total = folder_measures(new_sizes)
    tree, removed = marked_trees(before, after, old_sizes, new_sizes, names)
    rows = []
    labels = {path: display_path(path, names) for path in old.keys() | new}
    # Sort by components so each folder's descendants stay with it, even beside e.g. src-old/.
    def folder_order(path):
        return tuple((part.lower(), part) for part in labels[path].split("/")), path

    for folder in sorted(labels, key=folder_order):
        label = labels[folder] + "/" if folder else ". (root)"
        rows.append(folder_row(label, old.get(folder), new.get(folder)))
    rows.append(folder_row("Total", old_total, new_total, total=True))
    asset = Path(__file__).resolve().parents[1] / "assets" / "evidence-template.html"
    document = Template(asset.read_text(encoding="utf-8")).substitute(
        baseline=html_text(baseline_label), final=html_text(final_label), outcome=html_text(outcome), scope=html_text(scope),
        rows="\n".join(rows), tree=tree,
        removed=('<h3>Removed since baseline</h3><pre class="tree">' + removed + '</pre>') if removed else "")
    if names:
        names.check_html(document)
    return document
