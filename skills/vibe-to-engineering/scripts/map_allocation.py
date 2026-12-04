"""Check that map ranges and destinations agree with the approved plan."""
from gitrun import Fail
from mapledger import SAFE_VERSION
from plan_entries import SourceRange, parse_old_lines, relative_path, required_text


def required_count(value, name, minimum=1):
    if type(value) is not int or value < minimum:
        raise Fail("%s must be an integer of at least %d" % (name, minimum))
    return value


def required_rows(value, name):
    if not isinstance(value, list):
        raise Fail("%s must be a list" % name)
    return value


def merge_ranges(ranges):
    merged = []
    for item in sorted(ranges):
        if merged and merged[-1].source == item.source and item.start <= merged[-1].end + 1:
            previous = merged[-1]
            merged[-1] = previous._replace(end=max(previous.end, item.end))
        else:
            merged.append(item)
    return merged


def check_old_lines(path, cell, exact, sources, links):
    ranges = parse_old_lines(cell, sources, path)
    if exact:
        if any(not item.exact for item in ranges):
            raise Fail("exact evidence cannot use part of old-lines ranges for %s" % path)
        if merge_ranges(ranges) != merge_ranges(links):
            raise Fail("exact old-lines ranges differ from linked parts for %s" % path)
        return

    for link in links:
        if link.exact:
            if not any(item.exact and item.source == link.source and item.start <= link.start <= link.end <= item.end
                       for item in ranges):
                raise Fail("exact link needs a containing plain old-lines range for %s" % path)
        elif not any(not item.exact and link.overlaps(item) for item in ranges):
            raise Fail("inexact link needs an overlapping part of old-lines range for %s" % path)
    if any(not any(item.overlaps(link) for link in links) for item in ranges):
        raise Fail("old-lines range has no linked part for %s" % path)


def validate_map(data, plan):
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise Fail("unsupported migration map schema")
    required_text(data["project"], "project name")
    version = required_text(data["plan_version"], "plan version")
    if not SAFE_VERSION.fullmatch(version):
        raise Fail("unsafe plan version: use only letters, digits, ., _, and -")
    if plan.versions != {version}:
        raise Fail("visible plan version does not match map plan_version")
    if not plan.has_new_files_table:
        raise Fail("plan is missing its new-files table")
    known_parts, sources = {}, {}
    for source in required_rows(data["sources"], "sources"):
        path = relative_path(source["path"])
        if path not in plan.paths:
            raise Fail("source path is absent from the plan: %s" % path)
        if path in sources:
            raise Fail("source path is listed more than once: %s" % path)
        total = required_count(source["lines"], "source lines")
        sources[path] = total
        parts = required_rows(source["parts"], "source parts")
        for part in parts:
            part_id = required_text(part["id"], "part id")
            if part_id in known_parts:
                raise Fail("part id is listed more than once: %s" % part_id)
            required_text(part["label"], "part label")
            start = required_count(part["from"], "range start")
            end = required_count(part["to"], "range end", minimum=start)
            known_parts[part_id] = (path, start, end)
        next_line = 1
        for part in sorted(parts, key=lambda part: part["from"]):
            if part["from"] != next_line or part["to"] > total:
                raise Fail("source parts overlap or leave a gap: %s" % path)
            next_line = part["to"] + 1
        if next_line != total + 1:
            raise Fail("source parts do not cover all lines: %s" % path)

    phases = required_rows(data["phases"], "phases")
    headings = [(required_count(phase["number"], "phase number"), required_text(phase["title"], "phase title"))
                for phase in phases]
    if not headings or headings != plan.phases or len({n for n, _ in headings}) != len(headings):
        raise Fail("map phase numbers and titles differ from the plan headings")
    used_parts, file_paths = set(), set()
    for phase in phases:
        for file in required_rows(phase["files"], "phase files"):
            path = relative_path(file["path"])
            if path not in plan.paths:
                raise Fail("mapped file path is absent from the plan: %s" % path)
            if path not in plan.new_files:
                raise Fail("mapped file is missing a plan evidence row: %s" % path)
            if path in file_paths:
                raise Fail("mapped file path is listed more than once: %s" % path)
            file_paths.add(path)
            low = required_count(file["lines_low"], "estimated lower line count", minimum=0)
            high = required_count(file["lines_high"], "estimated upper line count", minimum=low)
            if plan.allocations and plan.allocations.get(path) != (phase["number"], low, high):
                raise Fail("mapped allocation differs from the approved phase or estimate for %s" % path)
            origins = required_rows(file["from"], "file origins")
            old_lines, exact = plan.new_files[path]
            no_source = old_lines == "none"
            if no_source and (origins or not exact):
                raise Fail("new file with old lines marked none must have no source links and exact evidence: %s" % path)
            if not no_source and not origins:
                raise Fail("new file with old lines must have a source link: %s" % path)
            links = []
            for origin in origins:
                part = required_text(origin["part"], "file origin part")
                if part not in known_parts:
                    raise Fail("mapped file names an unknown part: %s" % part)
                if type(origin["exact"]) is not bool:
                    raise Fail("part exactness must be true or false")
                links.append(SourceRange(*known_parts[part], origin["exact"]))
                used_parts.add(part)
            if all(link.exact for link in links) != exact:
                raise Fail("mapped link exactness does not match plan evidence for %s" % path)
            if not no_source:
                check_old_lines(path, old_lines, exact, sources, links)
    missing_files = plan.new_files.keys() - file_paths
    if missing_files:
        raise Fail("planned new file is missing from the map: %s" % sorted(missing_files)[0])
    if used_parts != known_parts.keys():
        raise Fail("source part is unused: %s" % sorted(known_parts.keys() - used_parts)[0])
