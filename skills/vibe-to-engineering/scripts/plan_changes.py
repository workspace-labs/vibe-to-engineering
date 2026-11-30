"""Apply an explicit plan to an inventory in memory. All paths in the projection retain their on-disk spelling."""
from collections import Counter, namedtuple
from pathlib import PureWindowsPath
import unicodedata

from treeview import display_path


class PlanError(ValueError):
    """Safe refusal: messages identify the row and reason without printing private paths."""


Projection = namedtuple("Projection", "before after totals")
Change = namedtuple("Change", "op source destinations estimates")


def path_key(path):
    return unicodedata.normalize("NFC", path.decode("utf-8", "surrogateescape")).casefold()


def prefixes(path):
    parts = path.split(b"/")
    return [b"/".join(parts[:end]) for end in range(1, len(parts) + 1)]


def relative_path(value, project, names):
    if (not isinstance(value, str) or not value.isprintable() or "\\" in value or PureWindowsPath(value).drive
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise PlanError("use a relative file path without absolute, empty, dot or .. components")
    if names:
        names.check_text(value)
        value = names.disk_path(project, value)
    rel = value.encode("utf-8")
    parts = [path_key(part) for part in rel.split(b"/")]
    if ".git" in parts or parts[0] == ".vibe-to-engineering":
        raise PlanError("path belongs to Git or the skill's own folder")
    return rel


def estimates_for(row, op, targets):
    """One size per writable destination. A split preserves the order of its paths."""
    if op in ("move", "remove"):
        if "lines" in row:
            raise PlanError("unexpected lines estimate for " + op)
        return []
    if "lines" not in row:
        raise PlanError("missing lines estimate")
    sizes = row["lines"] if op == "split" else [row["lines"]]
    if op == "split" and (not isinstance(sizes, list) or len(sizes) != len(targets)):
        raise PlanError("a split needs one lines estimate for each destination")
    bounds = []
    for size in sizes:
        if isinstance(size, str) and size in ("binary", "secret file", "symbolic link"):
            bounds.append(size)
        elif type(size) is int and size >= 0:
            bounds.append((size, size))
        elif (isinstance(size, list) and len(size) == 2 and all(type(n) is int for n in size)
              and 0 <= size[0] <= size[1]):
            bounds.append(tuple(size))
        else:
            raise PlanError("expected a nonnegative integer, ordered [low, high], or non-text label")
    return bounds


class DuplicateFields:
    """JSON object with a repeated key. Delay refusal until the enclosing row is known."""


def unique_fields(pairs):
    fields = dict(pairs)
    return fields if len(fields) == len(pairs) else DuplicateFields()


def parse_changes(data, project, names=None):
    if not isinstance(data, list):
        raise PlanError("changes must be a JSON array")
    fields = {"edit": {"from"}, "remove": {"from"}, "move": {"from", "to"},
              "split": {"from", "to"}, "new": {"to"}}
    changes = []
    for index, row in enumerate(data, 1):
        try:
            if isinstance(row, DuplicateFields):
                raise PlanError("a change repeats a JSON field")
            op = row.get("op") if isinstance(row, dict) else None
            if not isinstance(op, str) or op not in fields or set(row) - {"op", "lines"} != fields[op]:
                raise PlanError("unknown operation or missing/unexpected fields")
            source = relative_path(row["from"], project, names) if "from" in row else None
            targets = []
            if op == "split":
                if not isinstance(row["to"], list) or len(row["to"]) < 2:
                    raise PlanError("a split needs at least two destination paths")
                targets = row["to"]
            elif "to" in row:
                targets = [row["to"]]
            destinations = [relative_path(path, project, names) for path in targets]
            changes.append(Change(op, source, destinations, estimates_for(row, op, destinations)))
        except PlanError as error:
            raise PlanError("row %d: %s" % (index, error)) from error
    return changes


class Namespace:
    """Track both file and directory names, including case and Unicode aliases of an ancestor."""
    def __init__(self, found, folded):
        self.files = set(found.files)
        self.protected = {path_key(path.rstrip(b"/")) for path in set(found.ignored) | set(found.nested) | folded}
        self.spellings = {}
        self.directories = set()
        self.occupied = {path_key(path) for path in found.files}
        for path in set(found.files) | set(found.ignored) | set(found.nested):
            self.remember(path.rstrip(b"/"))
        for path in found.disk.folders if found.disk else ():
            if path:
                self.directories.add(path_key(path))
                self.remember(path)

    def remember(self, path):
        parts = prefixes(path)
        self.directories.update(path_key(part) for part in parts[:-1])
        for part in parts:
            self.spellings.setdefault(path_key(part), set()).add(part)

    def eligible(self, path):
        if any(path_key(part) in self.protected for part in prefixes(path)):
            raise PlanError("path is ignored or belongs to a nested repository")

    def reserve(self, path, retained):
        self.eligible(path)
        for part in prefixes(path):
            key = path_key(part)
            if (self.spellings.get(key, {part}) != {part}
                    or (key in self.occupied and not (part == path and retained))
                    or (part == path and key in self.directories)):
                raise PlanError("colliding destination (file, folder, duplicate or case-only spelling)")
        self.remember(path)
        self.occupied.add(path_key(path))


def project_changes(found, changes, folded, names=None):
    namespace = Namespace(found, folded)
    before = {path: ("unchanged", "unchanged") for path in found.files}
    after = dict(before)
    seen, targets = set(), set()
    counts = Counter()
    public = lambda path: display_path(path, names)
    for index, row in enumerate(changes, 1):
        op, source, destinations = row.op, row.source, row.destinations
        try:
            if source is not None:
                namespace.eligible(source)
                if source not in namespace.files:
                    raise PlanError("source is missing from the measured inventory")
                if source in seen:
                    raise PlanError("duplicate source: each before file can have only one state")
                seen.add(source)
                del after[source]
            for path in destinations:
                if path_key(path) in targets:
                    raise PlanError("duplicate or colliding destination")
                namespace.reserve(path, retained=(op == "split" and path == source))
                targets.add(path_key(path))
            if op == "edit":
                before[source] = after[source] = ("edited", "~ edited")
            elif op == "remove":
                before[source] = ("removed", "✗ removed")
            elif op == "move":
                target = destinations[0]
                before[source] = ("moved", "→ moves to " + public(target))
                after[target] = ("moved", "→ moved from " + public(source))
            elif op == "split":
                before[source] = ("split", "→ splits into " + ", ".join(map(public, destinations)))
                for target in destinations:
                    after[target] = ("split", "~ edited (split source retained)" if target == source
                                     else "+ new (split from " + public(source) + ")")
            else:
                after[destinations[0]] = ("new", "+ new")
            counts[op] += 1
        except PlanError as error:
            raise PlanError("row %d: %s" % (index, error)) from error

    # 'new' counts all new paths outside a move, including a split's replacement files. If the
    # original is retained, it is also one split output, but is not a new path.
    split_outputs = sum(len(row.destinations) for row in changes if row.op == "split")
    retained = sum(row.source in row.destinations for row in changes if row.op == "split")
    totals = dict(before=len(before), unchanged=len(before) - len(seen), edited=counts["edit"],
                  moved=counts["move"], split=counts["split"], removed=counts["remove"],
                  new=counts["new"] + split_outputs - retained, after=len(after),
                  retained=retained)
    return Projection(before, after, totals)
