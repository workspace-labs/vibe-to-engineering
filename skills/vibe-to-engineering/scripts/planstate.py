#!/usr/bin/python3 -I
"""Publish plan records and check baseline approval inside the project's locked state directory."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gitrun import Fail
from mapledger import pending_presentation
from plan_entries import PlanEntries, plan_fingerprint
from plan_sections import PublicFormError, check_plan_form
from platformgate import PlatformRefusal, require_supported_platform
from project_state import LEDGER, MAP_DATA, PLAN, require_untracked_state, resolve_project
from state_records import check_folder, check_record, locked_state, publish, snapshot

TARGETS = {"plan": PLAN, "append-ledger": LEDGER, "map-data": MAP_DATA}


def run(project, operation, data=None, *, names=None, presentation=None):
    if operation != "check-approval":
        require_untracked_state(project)
    if operation == "plan":
        document = data.decode("utf-8")
        check_plan_form(document, require_current=True)
        if names:
            names.check_html(document)
    with locked_state(project, create=operation != "check-approval") as (parent, directory):
        if operation == "check-approval":
            from mapledger import current_approval
            plan_info, plan = snapshot(directory, PLAN)
            if plan is None:
                raise Fail("the plan and its approval record are required")
            parsed = PlanEntries(plan.decode("utf-8"))
            versions = parsed.versions
            ledger_info, ledger = snapshot(directory, LEDGER)
            if ledger is None:
                raise Fail("the plan and its approval record are required")
            if len(versions) != 1:
                raise Fail("the plan must show one version")
            fingerprint = plan_fingerprint(project, plan)
            version = next(iter(versions))
            ledger_text = ledger.decode("utf-8")
            _, events, _, _, approved, _ = current_approval(
                ledger_text, version, fingerprint, require_open=True)
            if parsed.current_form:
                from mapledger import check_approved_presentation
                check_approved_presentation(project, ledger_text, version, fingerprint)
                parsed.check_sources(project, names, ledger_text, version, fingerprint)
            if (events[approved][2] != "DISPOSABLE FIXTURE CONFIRMED"
                    and not any(event == "DISPOSABLE FIXTURE CONFIRMED"
                                for _, event, _ in events[approved + 1:])):
                raise Fail("PLAN ONLY: record the owner's confirmation of a disposable project "
                           "with synthetic secrets before creating the baseline")
            check_folder(project, parent, directory)
            for name, info in ((PLAN, plan_info), (LEDGER, ledger_info)):
                check_record(directory, name, info)
            return
        name = TARGETS[operation]
        existing, old = snapshot(directory, name)
        ignore, contents = snapshot(directory, ".gitignore")
        if contents not in (None, b"*\n", b"*"):
            raise Fail("the state .gitignore must contain the single line *")
        proposals = {} if ignore else {".gitignore": (None, b"*\n")}
        if operation == "plan":
            ledger_info, ledger = snapshot(directory, LEDGER)
            if ledger and b"Plan presentation: " in ledger:
                proposals[LEDGER] = (ledger_info, pending_presentation(ledger))
        if operation == "append-ledger":
            from mapledger import (APPROVAL_EVENT, APPROVED_PRESENTATION, PRESENTATION,
                                   check_presentation, current_approval, ledger_headings)
            addition = data.decode("utf-8").splitlines(keepends=True)
            if any(row.startswith((PRESENTATION, APPROVED_PRESENTATION)) for row in addition):
                raise Fail("Only the plan renderer and approval command write presentation records.")
            if old and not old.endswith(b"\n"):
                old += b"\n"
            first_added = len(old.decode("utf-8").splitlines()) if old else 0
            data = (old or b"") + data
            lines = data.decode("utf-8").splitlines()
            approvals = [(i, e) for i, e, _ in ledger_headings(lines)
                         if i >= first_added and APPROVAL_EVENT.fullmatch(e)]
            if approvals:
                _, plan = snapshot(directory, PLAN)
                if plan is None:
                    raise Fail("Publish and present the plan before recording approval.")
                check_plan_form(plan.decode("utf-8"), require_current=True)
                parsed = PlanEntries(plan.decode("utf-8"))
                if len(approvals) != 1 or len(parsed.versions) != 1:
                    raise Fail("Record one approval for one visible plan version.")
                if not presentation:
                    raise Fail("To record approval, use --presentation with the receipt printed with the plan.")
                fingerprint = plan_fingerprint(project, plan)
                version = next(iter(parsed.versions))
                current_approval(data.decode("utf-8"), version, fingerprint, require_open=True)
                index, _ = approvals[0]
                check_presentation(project, lines[:index], fingerprint, presentation)
                local_index = index - first_added
                if not addition[local_index].endswith(("\r", "\n")):
                    addition[local_index] += "\n"
                addition.insert(local_index + 1, APPROVED_PRESENTATION + presentation + "\n")
                data = (old or b"") + "".join(addition).encode("utf-8")
        proposals[name] = (existing, data)
        publish(project, parent, directory, proposals, ignore)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("operation", choices=(*TARGETS, "check-approval"))
    parser.add_argument("--name-map", help="owner-held map for a current plan")
    parser.add_argument("--presentation", help="receipt printed when the owner was shown the plan")
    args = parser.parse_args()
    try:
        require_supported_platform()
        data = None
        if args.operation != "check-approval":
            data = sys.stdin.buffer.read()
            if not data:
                raise Fail("supply the complete new record on standard input")
            data.decode("utf-8")
        project = resolve_project(args.project)
        names = None
        if args.name_map:
            if args.operation not in ("plan", "check-approval"):
                raise ValueError("name maps apply to plan publication and approval checks")
            from private_names import load_name_map
            names = load_name_map(args.name_map, project)
        run(project, args.operation, data, names=names, presentation=args.presentation)
    except (Fail, PlatformRefusal, OSError, ValueError) as error:
        if args.name_map and not isinstance(error, PublicFormError):
            error = "confidential plan publication refused; check the source, labels and completed form"
        print("planstate.py: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
