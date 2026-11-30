"""Serialize the independently generated coverage rows, and compare them before rendering."""
import json
import os

from plan_important import SNAP_SUFFIX, check_important_form


def manifest_bytes(rows):
    return (json.dumps({"schema": 1, "rows": rows}, ensure_ascii=True, indent=2) + "\n").encode("ascii")


def check_for_print(html, document, current):
    manifest = html.with_name(html.name + SNAP_SUFFIX)
    if not current:
        if os.path.lexists(manifest):
            raise ValueError("a plan with a generated coverage record needs its current form marker")
        return document
    # Late import: the map publisher also uses the renderer for its own standalone document.
    from render_map import project_file
    try:
        with project_file(html.parent, (manifest.name,)) as source:
            payload = json.load(source)
        if (not isinstance(payload, dict) or payload.get("schema") != 1
                or not isinstance(payload.get("rows"), list)):
            raise ValueError()
        rows = payload["rows"]
        for row in rows:
            if (not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in ("path", "area", "reason"))
                    or (row.get("lines") is not None and (type(row["lines"]) != int or row["lines"] < 0))
                    or "lines" not in row):
                raise ValueError()
    except (OSError, UnicodeError, ValueError):
        raise ValueError("missing or invalid generated important-files record beside the plan") from None
    check_important_form(document, rows)
    from plan_print import print_citations
    return print_citations(document)
