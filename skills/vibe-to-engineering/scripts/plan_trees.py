#!/usr/bin/python3 -I
"""Fill the plan template's full inventories and every-file rows. Read a JSON change list from stdin."""
import sys

sys.dont_write_bytecode = True

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkpoint
from plan_changes import PlanError, parse_changes, prefixes, project_changes
from private_names import IncompleteMapping, load_name_map
from treeview import display_path, html_rows, html_text, inventory_summary, layout, plural


TEMPLATE = Path(__file__).resolve().parents[1] / "assets/plan-template.html"
GROUP_FROM_SAVED_FILES = 100


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise PlanError("a change repeats a JSON field")
    return result


def totals_text(t):
    return ("Before {before} = unchanged {unchanged} + edited {edited} + moved {moved} + split {split} + "
            "removed {removed}. After {after} = unchanged {unchanged} + edited {edited} + moved {moved} + "
            "retained split sources {retained} + new {new} (including new split parts).").format(**t)


def saved_table_marks(projection):
    # A retained split source describes its whole split on its one before row.
    states = dict(projection.after)
    states.update(projection.before)
    if len(projection.before) < GROUP_FROM_SAVED_FILES:
        return {path: mark for path, (_, mark) in states.items()}

    expanded = set()
    for path, (state, _) in states.items():
        if state != "unchanged":
            expanded.update(prefixes(path)[:-1])

    marks, groups = {}, Counter()
    for path, (state, mark) in states.items():
        if state == "unchanged":
            folder = next((parent for parent in prefixes(path)[:-1] if parent not in expanded), None)
            if folder is not None:
                groups[folder] += 1
                continue
        marks[path] = mark
    for folder, count in groups.items():
        marks[folder + b"/"] = plural(count, "file", "files") + ", unchanged"
    return marks


def every_file_rows(template, before_rows, projection, names):
    start = template.index('<tr><td class="path">{{FILE_PATH}}</td>')
    end = template.index("</tr>", start) + len("</tr>")
    prototype = template[start:end]
    changes = {row.path: row.mark for row in before_rows if row.kind not in ("folder", "saved")}
    changes.update(saved_table_marks(projection))
    rows = []
    for index, (path, mark) in enumerate(sorted(changes.items(), key=lambda item: display_path(item[0], names)), 1):
        row = re.sub(r"\{\{(FILE_(?:LINES|HOLDS)_(?:NOW|AFTER))\}\}",
                     lambda m: "{{%s_%d}}" % (m.group(1), index), prototype)
        rows.append(row.replace("{{FILE_PATH}}", html_text(display_path(path, names)))
                    .replace("{{FILE_CHANGE}}", html_text(mark)))
    return template[:start] + "\n".join(rows) + template[end:]


def render_plan(found, changes, state, names=None):
    options = dict(ignored=found.ignored, nested=found.nested,
                   state_dir=checkpoint.STATE_DIR.encode() if state else None, names=names)
    before_rows = layout(sorted(found.files), **options)
    folded = {row.path for row in before_rows if row.kind == "folded"}
    projection = project_changes(found, changes, folded, names)
    after_rows = layout(sorted(projection.after), fold_only=folded, **options)
    populated = every_file_rows(TEMPLATE.read_text(encoding="utf-8"), before_rows, projection, names)
    fields = {"FULL_TREE_BEFORE": html_rows(before_rows, projection.before),
              "FULL_TREE_AFTER": html_rows(after_rows, projection.after),
              "FILE_TOTALS": inventory_summary(found.files, found.ignored, found.nested, before_rows),
              "TREE_TOTALS": totals_text(projection.totals)}
    for name, value in fields.items():
        populated = populated.replace("{{" + name + "}}", value)
    if names:
        names.check_html(populated)
    return populated


def build_plan(project, data, names=None):
    changes = parse_changes(data, project, names)
    with checkpoint.current_inventory_view(project) as (store, git_project):
        found = checkpoint.survey(project, store, git_project)
        document = render_plan(found, changes, os.path.lexists(project / checkpoint.STATE_DIR), names)
        proposed = [path for row in changes for path in row.destinations if path != row.source]
        if proposed:
            # Even a path absent today can match the project's existing ignore rules.
            args = ["check-ignore", "-z", "--stdin"]
            view = {} if git_project else {"store": store, "work_tree": project}
            result = checkpoint.git(args, cwd=project, stdin=b"\0".join(b"./" + path for path in proposed) + b"\0",
                                    ok=(0, 1), quiet=True, **view)
            if result.stdout:
                raise PlanError("a planned destination matches the project's ignore rules")
    return document


def main(argv=None):
    checkpoint.configure_output()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="project to inventory, read-only")
    parser.add_argument("--name-map", help="absolute path to the owner-held map outside the project")
    args = parser.parse_args(argv)
    try:
        checkpoint.require_supported_platform()
        project = checkpoint.resolve_project(args.project)
        names = load_name_map(args.name_map, project)
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"), object_pairs_hook=unique_fields)
        sys.stdout.buffer.write(build_plan(project, data, names).encode("utf-8"))
        return 0
    except (ValueError, OSError, RuntimeError, checkpoint.Fail) as error:
        if args.name_map and not isinstance(error, (IncompleteMapping, PlanError)):
            error = "confidential plan refused; check the public path labels, name map and project"
        print("plan_trees.py: error: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
