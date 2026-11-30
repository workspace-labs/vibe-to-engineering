#!/usr/bin/python3 -I
"""List inspection leads from the saved names and the masked reader's text."""
import sys

sys.dont_write_bytecode = True

import json
from pathlib import Path
import re

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_changes import PlanError


from important_idioms import signals
from important_signals import AREAS


AREA_INDEX = {area.title: i for i, area in enumerate(AREAS)}
LOWER = re.compile(r"(?:^|[/._-])(?:__tests__|tests?|specs?|fixtures?|examples?|samples?|"
                   r"vendor(?:ed)?|generated|dist|min|node_modules)(?:[/._-]|$)", re.I)
MULTILINE_QUIET = re.compile(r"(?:\bexcept\b[^:\n]{0,100}:\s*$|\bcatch\s*(?:\([^)]{0,120}\))?\s*\{\s*$)")
BREAKS = re.compile(r"\r\n?|\n")


def physical_count(text):
    return text.count("\n") + text.count("\r") - text.count("\r\n") + int(bool(text) and not text.endswith(("\r", "\n")))


PROSE = (".md", ".rst", ".txt", ".css", ".scss", ".less")
TYPE_DECL = re.compile(r"^\s*(?:export\s+)?(?:declare\s+)?(?:type\s+[\w$]+(?:<[^;]{0,160}>)?\s*=|interface\s+[\w$]+\b)")
DECLARATIONS = re.compile(r"^\s*(?:import\s+type\b|import\s+[^;]{0,160}\s+from\s+|from\s+\S+\s+import\s+)")


def code_lines(lines, path):
    """Omit whole-line comments and type declarations when collecting executable signals."""
    block = False
    type_depth = 0
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if block:
            _, end, stripped = stripped.partition("*/")
            if not end:
                continue
            block = False
            stripped = stripped.lstrip()
        if stripped.startswith("/*"):
            _, end, stripped = stripped[2:].partition("*/")
            block = not end
            stripped = stripped.lstrip()
        if stripped.startswith(("//", "#", "--", "<!--")) or not stripped:
            continue
        if path.endswith((".ts", ".tsx", ".mts", ".cts")) and (type_depth or TYPE_DECL.match(stripped)):
            type_depth = max(0, type_depth + stripped.count("{") - stripped.count("}"))
            continue
        if not DECLARATIONS.match(stripped):
            yield index + 1, stripped


def classify(raw_path, label, masked, refused, possible_key_lines=()):
    """Return only the public path, fixed vocabulary and physical line numbers."""
    path = raw_path.decode("utf-8", "surrogateescape")
    path_words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", path)
    named = {i for i, area in enumerate(AREAS)
             if area.names.search(path) or area.names.search(path_words)}
    strong = {}
    ordinary = {}
    count = None
    if masked is not None:
        lines = BREAKS.split(masked)
        if not lines[-1]:
            lines.pop()
        count = len(lines)
        if not path.lower().endswith(PROSE):
            eligible = [None] * count
            for number, line in code_lines(lines, path.lower()):
                eligible[number - 1] = len(lines[number - 1]) - len(line)
                for i, area in enumerate(AREAS):
                    if i not in strong and area.strong and area.strong.search(line):
                        strong[i] = number
                    if i not in ordinary and area.ordinary and area.ordinary.search(line):
                        ordinary[i] = number
                if number > 1 and line in ("pass", "}", "};") and MULTILINE_QUIET.search(lines[number - 2]):
                    ordinary.setdefault(len(AREAS) - 1, number - 1)

            for title, is_strong, number in signals(lines, eligible, path.lower()):
                found = strong if is_strong else ordinary
                index = AREA_INDEX[title]
                found[index] = min(found.get(index, number), number)

    indexes = sorted(named | set(strong) | set(ordinary) | ({0} if possible_key_lines else set()))
    if not indexes and not refused:
        return None
    areas = [AREAS[i].title for i in indexes]
    reasons = []
    if possible_key_lines:
        reasons.append("possible key (line %d)" % min(possible_key_lines))
    for i in indexes:
        line = strong.get(i, ordinary.get(i))
        if line is not None or i in named:
            reasons.append(AREAS[i].reason + (" (line %d)" % line if line is not None else " (file name)"))
    if refused:
        reasons.append("Contents unavailable: " + refused)
        if not areas:
            areas.append("Unread saved file")
    lower = bool(LOWER.search(path))
    if lower:
        reasons.append("Lower priority (test, sample, generated or vendor path)")
    row = dict(path=label, area="; ".join(areas), reason="; ".join(reasons), lines=count, lower=lower)
    # Every strong signal outranks a weak one. Among equally strong files, break ties by
    # strong subject count, then subject order, total subjects and the unique public name.
    strength = 3 if possible_key_lines or strong else 2 if ordinary else 1 if named else 0
    lead = 0 if possible_key_lines else min(strong or ordinary or named or {len(AREAS)})
    priority = (lower, -strength, -(len(strong) + bool(possible_key_lines)), lead, -len(indexes), label)
    return priority, row


def important_rows(source, added=()):
    result = []
    requested = set(added)
    if len(requested) != len(added):
        raise PlanError("an added file is repeated")
    extra = []
    for path in source.paths:
        masked, reason, key_lines = source.read_with_lines(path)
        label = source.label(path)
        item = classify(path, label, masked, reason, key_lines)
        if label in requested:
            if item:
                raise PlanError("an added file is already in the program list")
            requested.remove(label)
            extra.append(dict(path=label, area="Added", reason="Added by the agent",
                              lines=physical_count(masked), lower=False))
        if item:
            result.append(item)
    source.verify()
    if requested:
        raise PlanError("an added file is outside the saved inventory")
    return [row for _, row in sorted(result, key=lambda pair: pair[0])] + sorted(extra, key=lambda r: r["path"])


def collect_project(project, names=None, added=(), extra=()):
    from read_source_files import open_sources
    return important_rows(open_sources(project, names, extra=extra), added)


def main():
    from platformgate import require_supported_platform, PlatformRefusal
    from read_source import Parser
    from read_source_files import SourceError, protected_paths
    parser = Parser(description=__doc__)
    parser.add_argument("--project", default=".")
    parser.add_argument("--name-map")
    parser.add_argument("--protect", action="append", default=[], metavar="PUBLIC_PATH")
    try:
        args = parser.parse_args()
        require_supported_platform()
        from checkpoint import resolve_project
        from private_names import load_name_map
        project = resolve_project(args.project)
        names = load_name_map(args.name_map, project)
        rows = collect_project(project, names, extra=protected_paths(project, names, args.protect))
        if names:
            names.check_values(rows)
        print(json.dumps(dict(listed=len(rows), lower_priority=sum(r["lower"] for r in rows),
                              files=rows), ensure_ascii=True, indent=2))
        return 0
    except PlatformRefusal as error:
        print(str(error), file=sys.stderr)
    except (PlanError, SourceError) as error:
        from source_mask import mask_source
        try:
            message = mask_source(str(error))
        except ValueError:
            message = "Cannot inventory the project with these public labels."
        print(message, file=sys.stderr)
    except Exception:
        print("Important-file inventory refused. Check the project and its public labels.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
