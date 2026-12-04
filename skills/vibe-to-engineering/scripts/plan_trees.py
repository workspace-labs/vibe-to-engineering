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
from plan_changes import PlanError, parse_changes, prefixes, project_changes, unique_fields
from plan_lines import Side, folder_rows, line_part, number, project_lines
from plan_measure import admit_project, measure_saved, protected_paths, require_separate_project
from private_names import IncompleteMapping, load_name_map
from treeview import display_path, html_rows, html_text, inventory_summary, layout, plural


TEMPLATE = Path(__file__).resolve().parents[1] / "assets/plan-template.html"
GROUP_FROM_SAVED_FILES = 100


def totals_text(t):
    return ("Before {before} = unchanged {unchanged} + edited {edited} + moved {moved} + split {split} + "
            "removed {removed}. After {after} = unchanged {unchanged} + edited {edited} + moved {moved} + "
            "retained split sources {retained} + new {new} (including new split parts).").format(
                **{key: format(value, ",d") for key, value in t.items()})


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
        marks[folder + b"/"] = plural(count, "file", "files", ",d") + ", unchanged"
    return marks


def every_file_rows(template, before_rows, projection, names, before, after):
    start = template.index('<tr><td class="path">{{FILE_PATH}}</td>')
    end = template.index("</tr>", start) + len("</tr>")
    prototype = template[start:end]
    changes = {row.path: row.mark for row in before_rows if row.kind not in ("folder", "saved")}
    saved_marks = saved_table_marks(projection)
    changes.update(saved_marks)
    rows = []
    for index, (path, mark) in enumerate(sorted(changes.items(), key=lambda item: display_path(item[0], names)), 1):
        row = re.sub(r"\{\{(FILE_HOLDS_(?:NOW|AFTER))\}\}",
                     lambda m: "{{%s_%d}}" % (m.group(1), index), prototype)
        grouped = path in saved_marks and path.endswith(b"/")
        if grouped:
            row = row.replace("<tr>", '<tr class="grouped">', 1)
        row = row.replace("{{FILE_LINES_NOW}}", html_text(before.cell(path, grouped)))
        row = row.replace("{{FILE_LINES_AFTER}}", html_text(after.cell(path, grouped)))
        rows.append(row.replace("{{FILE_PATH}}", html_text(display_path(path, names)))
                    .replace("{{FILE_CHANGE}}", html_text(mark)))
    return template[:start] + "\n".join(rows) + template[end:]


def allocation_rows(template, changes, after, names):
    """Give each mapped destination the bounds already shown in its file row."""
    start = template.index('<tr><td class="path">{{NEW_FILE_PATH}}</td>')
    end = template.index("</tr>", start) + len("</tr>")
    prototype = template[start:end]
    rows, unmeasured = [], []
    index = 0
    for change in changes:
        destinations = [change.source] if change.op == "edit" else change.destinations
        for path in destinations:
            index += 1
            size = after.files[path]
            label = html_text(display_path(path, names))
            if isinstance(size, str):
                unmeasured.append('<tr><td class="path">%s</td><td>%s</td><td>{{NEW_FILE_WHY_%d}}</td></tr>'
                                  % (label, html_text(size), index))
                continue
            row = prototype.replace("{{NEW_FILE_PATH}}", label)
            bounds = line_part(number(*size)) + (" line" if size == (1, 1) else " lines")
            row = row.replace("{{NEW_FILE_LINES_LOW}}–{{NEW_FILE_LINES_HIGH}} lines", bounds)
            row = re.sub(r"\{\{(NEW_FILE_[A-Z_]+)\}\}", lambda m: "{{%s_%d}}" % (m[1], index), row)
            if change.op in ("move", "edit"):
                row = "<!-- optional allocation row -->\n" + row + "\n<!-- /optional allocation row -->"
            rows.append(row)
    extra = ""
    if unmeasured:
        extra = ("<h3>Changed files without line counts</h3><table><thead><tr><th>File</th><th>Kind</th>"
                 "<th>Purpose</th></tr></thead><tbody>\n" + "\n".join(unmeasured) + "\n</tbody></table>")
    return (template[:start] + "\n".join(rows) + template[end:]).replace("{{UNMEASURED_OUTPUTS}}", extra)


def render_plan(found, changes, state, names=None, *, measured, identities=None, extra=()):
    options = dict(ignored=found.ignored, nested=found.nested,
                   state_dir=checkpoint.STATE_DIR.encode() if state else None, names=names, count_format=",d")
    before_rows = layout(sorted(found.files), **options)
    folded = {row.path for row in before_rows if row.kind == "folded"}
    projection = project_changes(found, changes, folded, names)
    after_rows = layout(sorted(projection.after), fold_only=folded, **options)
    if measured.keys() != projection.before.keys():
        raise PlanError("measurements do not cover the saved inventory")
    old, new = project_lines(measured, changes)
    before, after = Side(old, before_rows), Side(new, after_rows)
    populated = every_file_rows(TEMPLATE.read_text(encoding="utf-8"), before_rows, projection, names, before, after)
    populated = allocation_rows(populated, changes, after, names)
    fields = {"FULL_TREE_BEFORE": html_rows(before_rows, projection.before),
              "FULL_TREE_AFTER": html_rows(after_rows, projection.after),
              "FILE_TOTALS": inventory_summary(found.files, found.ignored, found.nested, before_rows, ",d"),
              "TREE_TOTALS": totals_text(projection.totals),
              "FILES_TOUCHED": format(sum(projection.totals[k] for k in ("moved", "split", "edited")), ",d"),
              "FOLDER_LINE_ROWS": folder_rows(before, after, names)}
    for suffix, side in (("BEFORE", before), ("AFTER", after)):
        total = side.inclusive[b""]
        fields["TOTAL_FILES_" + suffix] = format(total.files, ",d")
        fields["TOTAL_LINES_" + suffix] = total.count()
        fields["LARGEST_FILE_" + suffix] = side.largest_html(names)
    for name, value in fields.items():
        populated = populated.replace("{{" + name + "}}", value)
    if identities is not None:
        # Only individually listed files can supply map ranges. Grouped folders stay grouped.
        listed = saved_table_marks(projection)
        records = {"files": {display_path(path, names): identities[path] for path in sorted(identities.keys() & listed)},
                   "protected": sorted(display_path(path, names) for path in extra)}
        value = html_text(json.dumps(records, ensure_ascii=True, separators=(",", ":")))
        populated = populated.replace("<html ", '<html data-v2e-measurements="%s" ' % value, 1)
    if names:
        names.check_html(populated)
    return populated


def build_plan(project, data, names=None, extra=()):
    require_separate_project(project)
    changes = parse_changes(data, project, names)
    reader = admit_project(project, names, extra=extra)
    with checkpoint.current_inventory_view(project) as (store, git_project):
        try:
            found = checkpoint.survey(project, store, git_project)
        except (OSError, checkpoint.Fail):
            # Attribute an inventory race to its public path before the CLI handles other Git failures.
            reader.verify(())
            raise
        proposed = [path for row in changes for path in row.destinations if path != row.source]
        if proposed:
            # Even a path absent today can match the project's existing ignore rules.
            args = ["check-ignore", "-z", "--stdin"]
            view = {} if git_project else {"store": store, "work_tree": project}
            result = checkpoint.git(args, cwd=project, stdin=b"\0".join(b"./" + path for path in proposed) + b"\0",
                                    ok=(0, 1), quiet=True, **view)
            if result.stdout:
                raise PlanError("a planned destination matches the project's ignore rules")
        identities = {}
        measured = measure_saved(project, found, git_project, reader=reader, extra=extra, identities=identities)
        return render_plan(found, changes, os.path.lexists(project / checkpoint.STATE_DIR), names,
                           measured=measured, identities=identities, extra=extra)


def main(argv=None):
    checkpoint.configure_output()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="project to inventory, read-only")
    parser.add_argument("--name-map", help="absolute path to the owner-held map outside the project")
    parser.add_argument("--protect", action="append", default=[], metavar="PUBLIC_PATH",
                        help="extra protected project file; repeat for each public path")
    args = parser.parse_args(argv)
    try:
        checkpoint.require_supported_platform()
        project = checkpoint.resolve_project(args.project)
        names = load_name_map(args.name_map, project)
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"), object_pairs_hook=unique_fields)
        extra = protected_paths(project, names, args.protect)
        sys.stdout.buffer.write(build_plan(project, data, names, extra).encode("utf-8"))
        return 0
    except (ValueError, OSError, RuntimeError, checkpoint.Fail) as error:
        if args.name_map and not isinstance(error, (IncompleteMapping, PlanError)):
            error = "confidential plan refused; check the public path labels, name map and project"
        print("plan_trees.py: error: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
