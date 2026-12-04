#!/usr/bin/python3 -I
"""Render the approved migration plan's line map using the append-only ledger."""

import sys

sys.dont_write_bytecode = True

import argparse
import contextlib
import io
import json
import os
import re
import stat
import tempfile
import uuid
from pathlib import Path

if os.name == "posix":
    import fcntl

sys.path.insert(0, str(Path(__file__).resolve().parent))  # support isolated Python (-I)
import render_pdf
from checkpoint import check_state_folder
from gitrun import Fail, is_link
from map_allocation import validate_map
from map_layout import map_html
from mapledger import approved_map_name, phase_states
from mappair import MAP_HTML, MAP_PDF, PENDING_PAIR, check_pending, publish_pair, recover_pair
from migration_measure import measure_text
from plan_entries import PlanEntries, plan_fingerprint
from plan_measure import is_secret
from plan_sections import PublicFormError
from platformgate import PlatformRefusal, require_supported_platform
from private_names import load_name_map
from project_state import (LEDGER, MAP_DATA, PLAN, STATE_DIR, TrackedState, project_directory_fd,
                           project_file, regular_file, require_untracked_state, resolve_project)

MAP_TEMP = re.compile(r"\.v2e-(?:approved|map-recovery)-[0-9a-f]{32}\.tmp")


def state_paths(project):
    require_untracked_state(project)
    check_state_folder(project)
    state = project / STATE_DIR
    for name in (PLAN, LEDGER, MAP_DATA, MAP_HTML, MAP_PDF):
        regular_file(state / name, missing_ok=name in (MAP_HTML, MAP_PDF))
    if regular_file(state / PENDING_PAIR, missing_ok=True) is not None:
        with project_file(project, (STATE_DIR, PENDING_PAIR)) as pending:
            check_pending(pending, [MAP_PDF, MAP_HTML])
    return state


@contextlib.contextmanager
def approved_map_state(project, state):
    """Recover interrupted copies while keeping other refreshes out of publication."""
    open_state = (project_directory_fd(project, (STATE_DIR,)) if os.open in os.supports_dir_fd
                  else contextlib.nullcontext())
    with open_state as directory:
        if directory is not None:
            fcntl.flock(directory, fcntl.LOCK_EX)
        for name in os.listdir(state if directory is None else directory):
            if not MAP_TEMP.fullmatch(name):
                continue
            entry = state / name if directory is None else name
            with contextlib.suppress(FileNotFoundError):
                info = os.lstat(entry, dir_fd=directory)
                if stat.S_ISREG(info.st_mode) and (directory is not None or not is_link(str(entry))):
                    os.unlink(entry, dir_fd=directory)
        yield directory


def read_approved_map(project, version, run=1, fingerprint=None):
    """Read the saved approval as data, using the same safe opener as the plan."""
    name = approved_map_name(version, run)
    if run > 1 and regular_file(project / STATE_DIR / name, missing_ok=True) is None:
        # Older renderers used one global version namespace. Reuse a legacy copy
        # only when the fingerprint independently recorded for this run agrees.
        name = approved_map_name(version)
        if fingerprint is None:
            raise Fail("cannot bind legacy approved copy to this run")
    try:
        regular_file(project / STATE_DIR / name)
        with project_file(project, (STATE_DIR, name)) as source:
            saved = json.load(source)
    except (OSError, ValueError, Fail) as error:
        raise Fail("approved map copy %s is missing or unreadable: %s" % (name, error)) from error
    if not isinstance(saved, dict) or saved.get("plan_version") != version:
        raise Fail("approved map copy %s has an invalid version" % name)
    if fingerprint is not None and saved.get("plan_fingerprint") != fingerprint:
        raise Fail("approved map copy %s has a different plan fingerprint" % name)
    return saved


def create_approved_map(project, state, name, body):
    """Publish a fully written copy without replacing a previous approval."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    with contextlib.ExitStack() as opened:
        directory = None
        if os.open in os.supports_dir_fd:
            directory = opened.enter_context(project_directory_fd(project, (STATE_DIR,)))
            state = Path()
        target = state / name
        temporary = state / (".v2e-approved-%s.tmp" % uuid.uuid4().hex)
        fd = os.open(temporary, flags, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as destination:
                destination.write(body + "\n")
                destination.flush()
                os.fsync(destination.fileno())
            if directory is None:
                os.link(temporary, target)
            else:
                os.link(temporary, target, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        finally:
            os.unlink(temporary, dir_fd=directory)


def record_approved_map(project, data, run):
    version = data["plan_version"]
    name = approved_map_name(version, run)
    body = json.dumps(data, sort_keys=True)
    try:
        create_approved_map(project, state_paths(project), name, body)
    except FileExistsError:
        if json.dumps(read_approved_map(project, version, run), sort_keys=True) != body:
            raise Fail("map data differs from its approved copy %s" % name)


def phase_identity(phase):
    return phase["title"], {file["path"] for file in phase["files"]}


def check_completed_phases(project, phases, progress, current_version, *, earlier):
    """Tie every displayed completion to the phase approved at that event."""
    archived = {}
    for phase in phases:
        number = phase["number"]
        if progress.states[number] != "Done":
            continue
        version = progress.completions[number]
        completed_earlier = version != current_version
        if completed_earlier != earlier:
            continue
        try:
            if version not in archived:
                fingerprint = progress.fingerprints.get(version)
                if not fingerprint:
                    raise Fail("no recorded plan fingerprint for v%s" % version)
                archived[version] = read_approved_map(project, version, progress.run, fingerprint)
            matches = [item for item in archived[version]["phases"]
                       if type(item["number"]) is int and item["number"] == number]
            if len(matches) != 1 or phase_identity(matches[0]) != phase_identity(phase):
                raise Fail("title or file paths differ from the approved map for v%s" % version)
        except (Fail, KeyError, TypeError) as error:
            raise Fail("Phase %s cannot carry completion: %s" % (number, error)) from error


def actual_lines(project, relative, current_form=False):
    if current_form and is_secret(os.fsencode(relative)):
        return "secret file"
    try:
        with project_file(project, relative.split("/")) as source:
            if current_form:
                measured = measure_text(source.read())
                return str(measured.lines) if measured.kind == "text" else measured.kind
            # Legacy approved maps retain their original byte-oriented line rule.
            # Universal newlines count CRLF once, handle CR, and include a final unterminated line.
            with io.TextIOWrapper(source, encoding="latin-1", newline=None) as lines:
                return str(sum(1 for _ in lines))
    except (OSError, Fail):
        return "missing"


def theme_css():
    theme = Path.home() / STATE_DIR / "map-theme.css"
    if not os.path.lexists(theme):
        return ""
    regular_file(theme)
    css = theme.read_text(encoding="utf-8")
    if "<" in css:
        raise Fail("map theme contains a less-than sign")
    problem = render_pdf.css_problem(css)
    if problem:
        raise Fail("map theme: %s" % problem)
    return css


def read_map_inputs(project):
    inputs = {}
    for name in (PLAN, LEDGER, MAP_DATA):
        with project_file(project, (STATE_DIR, name)) as source:
            inputs[name] = source.read()
    return inputs


def render_project(project, names=None):
    require_untracked_state(project)
    check_state_folder(project)
    state = project / STATE_DIR
    with approved_map_state(project, state) as directory:
        for name in (MAP_HTML, MAP_PDF):
            regular_file(state / name, missing_ok=True)
        recover_pair(state, directory, lambda name: project_file(project, (STATE_DIR, name)), MAP_PDF, MAP_HTML)
        return render_locked(project, state_paths(project), directory, names)


def render_locked(project, state, directory, names):
    inputs = read_map_inputs(project)
    try:
        data = json.loads(inputs[MAP_DATA].decode("utf-8"))
        if names:
            names.check_html(inputs[PLAN].decode("utf-8"))
            names.check_values(data)
            names.check_text(inputs[LEDGER].decode("utf-8"))
        plan = PlanEntries(inputs[PLAN].decode("utf-8"))
        validate_map(data, plan)
        fingerprint = plan_fingerprint(project, inputs[PLAN])
        if plan.current_form:
            from mapledger import check_approved_presentation
            check_approved_presentation(project, inputs[LEDGER].decode("utf-8"), data["plan_version"], fingerprint)
        if data["plan_fingerprint"] != fingerprint:
            raise Fail("plan fingerprint does not match the current plan HTML")
    except (KeyError, TypeError) as error:
        raise Fail("invalid migration-map.json structure: %s" % error) from error
    progress = phase_states(
        inputs[LEDGER].decode("utf-8"), data["plan_version"], fingerprint,
        (phase["number"] for phase in data["phases"]),
    )
    def count_file(path):
        relative = names.disk_path(project, path) if names else path
        return actual_lines(project, relative, plan.current_form)

    if plan.current_form:
        plan.check_sources(project, names, inputs[LEDGER].decode("utf-8"), data["plan_version"], fingerprint, progress)
        for source in data["sources"]:
            original = plan.measurements.get(source["path"])
            if not original or original[0] != source["lines"]:
                raise Fail("source line count differs from the approved measurement for " + source["path"])
    elif not progress.started:
        for source in data["sources"]:
            path = source["path"]
            measured = count_file(path)
            if measured != str(source["lines"]):
                raise Fail("source line count differs from the map for %s (measured: %s)" % (path, measured))
    phases, version = data["phases"], data["plan_version"]
    check_completed_phases(project, phases, progress, version, earlier=True)
    if not plan.allocations and plan.new_files:
        try:
            archived = read_approved_map(project, version, progress.run, fingerprint)
        except Fail as error:
            raise Fail("legacy plan lacks approved allocations; revise the plan before the first map") from error
        if archived != data:
            raise Fail("legacy map differs from its write-once approved copy")
    record_approved_map(project, data, progress.run)
    check_completed_phases(project, phases, progress, version, earlier=False)
    theme = theme_css()
    actual = {file["path"]: count_file(file["path"])
              for phase in data["phases"] if progress.states[phase["number"]] == "Done" for file in phase["files"]}
    document = map_html(data, progress, actual, theme, verified_allocation=bool(plan.allocations))
    if names:
        names.check_html(document)
    problems = render_pdf.static_problems(document)
    if render_pdf.PLACEHOLDER.search(document) or problems:
        raise Fail("map is not static and self-contained: %s" % (", ".join(problems) or "unfilled placeholder"))
    with tempfile.TemporaryDirectory(prefix=".v2e-map-", dir=state) as scratch:
        draft_html, draft_pdf = Path(scratch) / MAP_HTML, Path(scratch) / MAP_PDF
        draft_html.write_text(document, encoding="utf-8")
        code = render_pdf.print_map(["render_pdf.py", str(draft_html), str(draft_pdf)])
        if code:
            return code
        state_paths(project)
        if read_map_inputs(project) != inputs:
            raise Fail("plan, ledger or map changed during printing; refresh again")
        publish_pair(draft_pdf, draft_html, state, directory)
    print("wrote %s and %s" % (state / MAP_HTML, state / MAP_PDF))
    return 0


def main(argv):
    confidential = False
    try:
        require_supported_platform()
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--project", required=True)
        parser.add_argument("--name-map", help="absolute path to the owner-held confidential name map")
        options = parser.parse_args(argv[1:])
        confidential = options.name_map is not None
        project = resolve_project(options.project)
        names = load_name_map(options.name_map, project)
        if names:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = render_project(project, names)
            print("Confidential map written." if code == 0 else "Confidential map printing failed.")
            render_pdf.report_sandbox_hint(code)
            return code
        return render_project(project)
    except (Fail, PlatformRefusal, OSError, UnicodeError, ValueError, OverflowError) as error:
        if confidential and not isinstance(error, (TrackedState, PublicFormError)):
            error = "confidential map refused; check the name map, plan and ledger"
        print("render_map.py: error: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
