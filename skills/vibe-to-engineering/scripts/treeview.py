"""Shared checkpoint inventory layout, including folded exclusions and owner-held display names."""
from collections import namedtuple
from html import escape

def plural(count, one, many, count_format="d"):
    return format(count, count_format) + " " + (one if count == 1 else many)


MARKS = {"ignored": "[ignored]", "nested": "[nested repository]", "state": "[the skill's own folder]"}
Row = namedtuple("Row", "line path kind mark")


def visible_name(component):
    """Keep a path on one line. Distinguish undecodable bytes from Unicode and from literal escapes."""
    pieces = []
    for char in component:
        code = ord(char)
        if char == "\\":
            pieces.append("\\\\")
        elif 0xdc80 <= code <= 0xdcff:
            pieces.append("\\x%02x" % (code - 0xdc00))
        elif not char.isprintable():
            pieces.append("\\u%04x" % code if code <= 0xffff else "\\U%08x" % code)
        else:
            pieces.append(char)
    return "".join(pieces)


def display_path(rel, names=None):
    parts = rel.decode("utf-8", "surrogateescape").split("/")
    return "/".join(visible_name(names.display(part) if names and part else part) for part in parts)


def html_text(value):
    # Literal template delimiters in names must survive the renderer's unfilled-field check.
    return escape(value).replace("{", "&#123;").replace("}", "&#125;")


def layout(saved, depth=None, full=True, ignored=(), nested=(), state_dir=None, names=None, fold_only=None,
           count_format="d"):
    """Build rows once for terminal, HTML or table use. Path keys retain the inventory's original bytes."""
    root = {}
    repos = set(nested or ()) | {rel for rel in ignored or () if rel.endswith(b"/")}
    leaves = [(rel, "saved") for rel in saved]
    if full:
        leaves += [(rel, "ignored") for rel in ignored or () if not rel.endswith(b"/")]
        leaves += [(rel, "nested") for rel in sorted(repos)] + ([(state_dir + b"/", "state")] if state_dir else [])
    for rel, kind in leaves:
        node, parts = root, rel.rstrip(b"/").split(b"/")
        # Check even the components concealed in a folded folder, as in the original inventory.
        public = display_path(rel.rstrip(b"/"), names).split("/")
        for component, label in zip(parts[:-1], public[:-1]):
            node = node.setdefault((label + "/", component + b"/"), {})
        label = public[-1] + ("/" if rel.endswith(b"/") else "")
        node[(label, parts[-1] + (b"/" if rel.endswith(b"/") else b""))] = kind

    def count(node):
        found = {"saved": 0, "ignored": 0, "nested": 0, "state": 0}
        for child in node.values():
            for kind, number in (count(child).items() if isinstance(child, dict) else [(child, 1)]):
                found[kind] += number
        return found

    rows = []

    def walk(node, prefix, parent, level):
        keys = sorted(node, key=lambda k: (not k[0].endswith("/"), k[0].lower(), k))
        for position, key in enumerate(keys):
            name, raw = key
            rel = parent + raw
            last = position == len(keys) - 1
            child = node[key]
            line = prefix + ("└── " if last else "├── ") + name
            if not isinstance(child, dict):
                rows.append(Row(line, rel, child, MARKS.get(child)))
                continue
            found = count(child)
            if (found["ignored"] and not (found["saved"] or found["nested"])
                    and (fold_only is None or rel in fold_only)):
                rows.append(Row(line, rel, "folded",
                                "[ignored — %s]" % plural(found["ignored"], "file", "files", count_format)))
            elif depth is not None and level >= depth:
                counts = [plural(found["saved"], "file", "files")] + (
                    ["%d ignored" % found["ignored"]] if found["ignored"] else []) + (
                    [plural(found["nested"], "nested repository", "nested repositories")] if found["nested"] else [])
                rows.append(Row("%s (%s)" % (line, " · ".join(counts)), rel, "folder", None))
            else:
                rows.append(Row(line, rel, "folder", None))
                walk(child, prefix + ("    " if last else "│   "), rel, level + 1)

    walk(root, "", b"", 1)
    return rows


def inventory_summary(saved, ignored, nested, rows, count_format="d"):
    if ignored is None or nested is None:
        return ("%s saved — this checkpoint did not record which files git ignored or which nested repositories "
                "there were" % plural(len(saved), "file", "files", count_format))
    repos = set(nested) | {rel for rel in ignored if rel.endswith(b"/")}
    folded = sum(row.kind == "folded" for row in rows)
    return "%s saved · %s ignored%s · %s" % (
        plural(len(saved), "file", "files", count_format),
        format(sum(not rel.endswith(b"/") for rel in ignored), count_format),
        " (%s)" % plural(folded, "folder", "folders", count_format) if folded else "",
        plural(len(repos), "nested repository", "nested repositories", count_format))


def html_rows(rows, marks):
    lines = []
    for row in rows:
        css, mark = marks.get(row.path, ("", row.mark)) if row.kind == "saved" else ("", row.mark)
        line = html_text(row.line + ("  " + mark if mark else ""))
        lines.append('<span class="%s">%s</span>' % (html_text(css), line) if css else line)
    return "\n".join(lines)


def html_tree(saved, marks, ignored=(), nested=(), state_dir=None, names=None):
    return html_rows(layout(saved, ignored=ignored, nested=nested, state_dir=state_dir, names=names), marks)


def print_tree(title, saved, depth, full=False, ignored=(), nested=(), state_dir=None, names=None):
    """Print the shared layout and inventory counts for the checkpoint CLI."""
    rows = layout(saved, depth, full, ignored, nested, state_dir, names)
    print(title)
    column = min(max([len(row.line) for row in rows if row.mark] or [0]), 40) + 2
    for row in rows:
        print((row.line + "  ").ljust(column) + row.mark if row.mark else row.line)
    if not full:
        print("\n%d files" % len(saved))
    else:
        print("\n" + inventory_summary(saved, ignored, nested, rows))
        if ignored is not None and nested is not None:
            print("[ignored], [nested repository]: never touched, not in checkpoints")
