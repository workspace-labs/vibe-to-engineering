#!/usr/bin/python3 -I
"""Show or search masked, numbered lines of saved working files. No history reads."""
import sys

sys.dont_write_bytecode = True

import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import re
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkpoint
from plan_changes import PlanError
from platformgate import PlatformRefusal
from private_names import load_name_map
from read_source_files import SourceError, open_sources, protected_paths, public_text
from source_mask import mask_source
from source_display import MAX_OUTPUT_CHARS, Output, Position, terminal

MAX_FILES = 5000
MAX_QUERY = 128


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's diagnostics otherwise echo bad patterns, user text, and paths.
        raise SourceError("invalid arguments; use --help for the accepted options")


def parser():
    p = Parser(description=__doc__)
    p.add_argument("--project", default=".")
    p.add_argument("--name-map")
    p.add_argument("--protect", action="append", default=[], metavar="PUBLIC_PATH")
    commands = p.add_subparsers(dest="mode", required=True)
    show = commands.add_parser("show")
    show.add_argument("paths", nargs="+", metavar="PUBLIC_PATH")
    show.add_argument("--lines", action="append", default=[], metavar="N,A-B")
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--regex", action="store_true",
                        help="fixed-width atoms, character classes, anchors and alternatives; no repetition or groups")
    search.add_argument("--folder")
    search.add_argument("--glob")
    search.add_argument("--context", type=int, default=1, choices=range(4))
    return p


def matcher(query, regex):
    if not 1 <= len(query) <= MAX_QUERY:
        raise SourceError("query must contain 1 to %d characters" % MAX_QUERY)
    if not regex:
        return lambda line: query in line
    # Each branch consumes at most one character per atom. Disallow every
    # repetition, group, lookaround and backreference, including dialect escapes.
    escaped = bracket = False
    for ch in query:
        if escaped:
            if ch.isalnum() and ch not in "dswDSWbB":
                raise SourceError("unsupported regex escape")
            escaped = False
        elif ch == "\\":
            escaped = True
        elif bracket:
            bracket = ch != "]"
        elif ch == "[":
            bracket = True
        elif ch in "(){}*+?":
            raise SourceError("regex groups and repetition are unsupported")
    if bracket or escaped:
        raise SourceError("invalid regex")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", FutureWarning)
            return re.compile(query).search
    except (re.error, OverflowError, FutureWarning):
        raise SourceError("invalid regex") from None


def records(content):
    return (content[:-1] if content.endswith("\n") else content).split("\n") if content else []


def selected_lines(specs, count):
    if not specs:
        return range(1, count + 1)
    intervals = []
    for field in ",".join(specs).split(","):
        if not re.fullmatch(r"[1-9][0-9]{0,7}(?:-[1-9][0-9]{0,7})?", field) or len(intervals) >= 64:
            raise SourceError("give up to 64 inclusive line numbers or ranges")
        first, sep, last = field.partition("-")
        start, stop = int(first), int(last if sep else first)
        if not start <= stop <= count:
            raise SourceError("line range exceeds or reverses the file's %d lines" % count)
        intervals.append((start, stop))
    merged = []
    for start, stop in sorted(intervals):
        if merged and start <= merged[-1][1] + 1:
            merged[-1] = merged[-1][0], max(stop, merged[-1][1])
        else:
            merged.append((start, stop))
    return [n for start, stop in merged for n in range(start, stop+1)]


def show(sources, args):
    # Look up only public inventory labels; never treat input as a disk path.
    by_label = {sources.label(path): path for path in sources.paths}
    out = Output()
    refused = total_lines = 0
    for index, label in enumerate(args.paths, 1):
        path = by_label.get(label)
        if path is None:
            reason = sources.unlisted(label)
            label = (terminal(public_text(mask_source(label), sources.names))
                     if reason != "outside the saved inventory" and len(label) <= 1024 else "<requested path>")
        else:
            content, reason = sources.read(path)
        if reason:
            if len(args.paths) == 1:
                raise SourceError("%s: %s" % (label, reason))
            out.add(Position(index, label, 0), reason)
            refused += 1
            continue
        lines = records(content)
        total_lines += len(lines)
        wanted = selected_lines(args.lines, len(lines))
        if not lines:
            out.add(Position(index, label, 0), "empty file")
        for n in wanted:
            out.add(Position(index, label, n), lines[n-1])
    def summary(shown, omitted):
        return ["%d of %d requested lines shown across %d requested files (%d total file lines, %d refused)." %
                (shown, shown + omitted, len(args.paths), total_lines, refused)]
    return out.finish(summary), int(bool(refused))


def render(sources, args):
    if args.mode == "show":
        return show(sources, args)
    matches = matcher(args.query, args.regex)
    folder = args.folder.rstrip("/") + "/" if args.folder else ""
    if args.glob and (len(args.glob) > MAX_QUERY or args.glob.count("*") > 1):
        raise SourceError("file patterns allow up to %d characters and one star" % MAX_QUERY)
    paths = sorted((sources.label(p), p) for p in sources.paths)
    chosen = [(label, p) for label, p in paths if label.startswith(folder)
              and (not args.glob or fnmatchcase(label, args.glob))]
    out = Output()
    hits = refused = searched = 0
    for index, (label, path) in enumerate(chosen, 1):
        if searched == MAX_FILES:
            break
        content, reason = sources.read(path)
        if reason:
            refused += 1
            out.add(Position(index, label, 0), reason)
            continue
        searched += 1
        lines = records(content)
        previous = 0
        for n, line in enumerate(lines, 1):
            if matches(line):
                hits += 1
                start = max(previous + 1, n - args.context, 1)
                end = min(len(lines), n + args.context)
                for number in range(start, end + 1):
                    out.add(Position(index, label, number), lines[number-1])
                previous = end

    def summary(shown, omitted):
        result = ["%d matching lines; %d matching/context lines shown; %d matching/context lines omitted" %
                  (hits, shown, omitted),
                  "%d saved files selected; %d searched; %d refused; %d outside the folder or pattern" %
                  (len(chosen), searched, refused, len(paths)-len(chosen))]
        checked = searched + refused
        if checked < len(chosen):
            start = Position(checked+1, chosen[checked][0], 0)
            end = Position(len(chosen), chosen[-1][0], 0)
            result.append("%d selected files unsearched, from #%d to #%d in selection order (%s to %s)." %
                          (len(chosen)-checked, start.file_number, end.file_number, start.file_label(), end.file_label()))
        return result
    return out.finish(summary), 0



def run(args):
    project = checkpoint.resolve_project(args.project)
    names = load_name_map(args.name_map, project)
    sources = open_sources(project, names, protected_paths(project, names, args.protect))
    report, code = render(sources, args)
    sources.verify()
    if names:
        names.check_text(report)
    print(report)
    return code


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        checkpoint.require_supported_platform()
        return run(args)
    except PlanError as error:
        try:
            message = mask_source(str(error))
        except ValueError:
            message = "an entry is unreadable, missing or changed"
        diagnostic = "read_source.py: %s" % message
        print(diagnostic if len(diagnostic) < MAX_OUTPUT_CHARS else "read_source.py: entry changed or unavailable",
              file=sys.stderr)
    except (SourceError, PlatformRefusal) as error:
        diagnostic = "read_source.py: %s" % error
        print(diagnostic if len(diagnostic) < MAX_OUTPUT_CHARS else "read_source.py: request refused",
              file=sys.stderr)
    except Exception:
        # Git, codecs, regex parsers and OS exceptions may contain source or private paths.
        print("read_source.py: inventory, file identity or name-map check failed; nothing shown", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
