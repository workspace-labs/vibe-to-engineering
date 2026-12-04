#!/usr/bin/python3 -I
"""Publish the terminal ledger outcome and a measured comparison of two stored checkpoints."""
import sys

sys.dont_write_bytecode = True

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import re
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkpoint
import render_pdf
import state_records
from final_checkpoint import DISK_MARK, FINAL_LABEL, RECEIPT, receipt_bytes, require_disk
from gitrun import Fail, blob_id, git
from mapledger import (FINAL_OUTCOMES, approval_runs, current_approval, ledger_headings, unfenced_lines, update_warnings,
                       warnings_at_run_start)
from migration_measure import evidence_html
from plan_entries import PlanEntries, plan_fingerprint
from platformgate import PlatformRefusal, require_supported_platform
from private_names import load_name_map
from project_state import LEDGER, PLAN
from trusted_tools import external_temp_root

HTML = "Migration-Evidence.html"
PDF = "Migration-Evidence.pdf"


def check_gap_details(gap_details, warnings):
    """Require one recorded covering check per accepted behavior, without changing its original text."""
    accepted = {label for label, decision in warnings.items() if decision == "ACCEPTED BY OWNER"}
    labels = sorted(warnings, key=len, reverse=True)
    listed = set()
    for detail in gap_details:
        # A behavior or its covering check can itself contain the separator.
        # Match the longest known label, including open/closed labels with a shared prefix.
        label = next((name for name in labels
                      if detail.startswith(name + " — ") or detail == name + " —"), None)
        if label not in accepted:
            raise Fail("a Not verified row has no matching ACCEPTED BY OWNER decision in this run")
        if not detail[len(label) + len(" — "):].strip():
            raise Fail("a Not verified row is missing its covering check")
        if label in listed:
            raise Fail("the recorded final outcome repeats a Not verified behavior")
        listed.add(label)
    if listed != accepted:
        raise Fail("the recorded final outcome is missing a Not verified row for an accepted behavior")


def recorded_outcome(ledger):
    lines = ledger.splitlines()
    events = list(ledger_headings(lines))
    if not events or events[-1][1] not in FINAL_OUTCOMES:
        raise Fail("the latest ledger event must record the final outcome")
    runs = list(approval_runs(events))
    if not runs or runs[-1][1] != len(events) - 1:
        raise Fail("the final outcome must belong to a recorded migration run")
    run = len(runs)
    first = runs[-1][0]
    line, event, _ = events[-1]
    warnings = warnings_at_run_start(lines, events, first)
    update_warnings(lines[events[first][0]:line], warnings)
    body = lines[line + 1:]
    fields = {}
    for index, record in unfenced_lines(body):
        match = re.fullmatch(r"(Baseline|Final) checkpoint: (\S+)", record)
        if match:
            role, label = match.groups()
            if role in fields:
                raise Fail("more than one recorded " + role.lower() + " checkpoint")
            checkpoint.check_label(label)
            fields[role] = label
            body[index] = None
    if set(fields) != {"Baseline", "Final"}:
        raise Fail("the final outcome must record both Baseline checkpoint and Final checkpoint")
    baseline, final = fields["Baseline"], fields["Final"]
    if baseline == final:
        raise Fail("baseline and final checkpoint labels are the same")
    final_match = FINAL_LABEL.fullmatch(final)
    prefix = "" if run == 1 else "r%d-" % run
    if not final_match or (final_match["prefix"] or "") != prefix or baseline != prefix + "00-baseline":
        raise Fail("the recorded checkpoint labels do not identify this run's baseline and final")
    details = [row for row in body if row is not None]
    gaps, failures = update_warnings(details, warnings)
    check_gap_details(gaps, warnings)
    if ("OPEN" in warnings.values()
            or (event.endswith("ACCEPTED VERIFICATION GAPS") and not gaps)
            or (event.endswith("APPROVED BASELINE FAILURES") != failures)
            or (event.endswith("ALL GREEN") and gaps)):
        raise Fail("the recorded final outcome and its verification exceptions disagree")
    return baseline, final, "\n".join([event] + details).strip("\n")


def approved_scope(project, ledger, plan):
    """Use phase titles only when the saved plan is the version approved in this run."""
    events = list(ledger_headings(ledger.splitlines()))
    _, _, approvals = list(approval_runs(events))[-1]
    _, version = approvals[-1]
    scope = "Folder changes and project checks in approved plan v%s." % version
    if plan is not None:
        fingerprint = plan_fingerprint(project, plan)
        try:
            current_approval(ledger, version, fingerprint)
        except Fail:
            pass  # Older records may lack the exact approved document.
        else:
            phases = PlanEntries(plan.decode("utf-8")).phases
            if phases:
                return scope + " " + " · ".join("Phase %d — %s" % item for item in phases)
    return scope + " Individual phase titles could not be confirmed from the saved plan."


class PrintFailure(Fail):
    def __init__(self, detail, status):
        super().__init__(detail)
        self.status = status


def printed_bytes(project, data, names):
    # Only the guarded publisher opens state destinations. Print these exact bytes in external scratch.
    with tempfile.TemporaryDirectory(prefix="v2e-evidence-", dir=external_temp_root(project)) as scratch:
        source, target = Path(scratch) / HTML, Path(scratch) / PDF
        source.write_bytes(data)
        errors = io.StringIO()
        with redirect_stderr(errors), redirect_stdout(io.StringIO()):
            result = render_pdf.render_plan(["render_pdf.py", str(source), str(target)], names, project=project)
        if result:
            detail = errors.getvalue().strip() or "PDF renderer returned %d" % result
            if names is not None:
                detail = "the confidential PDF renderer failed (code %d)" % result
            raise PrintFailure(detail, result)
        return target.read_bytes()


def generate(project, names=None):
    checkpoint.require_untracked_state(project)
    with state_records.locked_state(project) as (parent, directory):
        def read(name):
            return state_records.snapshot(directory, name)

        ledger_info, ledger = read(LEDGER)
        if ledger is None:
            raise Fail("the ledger has no recorded final outcome")
        ledger_text = ledger.decode("utf-8")
        baseline, final, outcome = recorded_outcome(ledger_text)
        plan_info, plan = read(PLAN)
        scope = approved_scope(project, ledger_text, plan)
        # Unlike recovery, this report never uses the ignored-file HMAC key.
        store = checkpoint.read_store(project, read_key=False)
        base_id, final_id = checkpoint.resolve(store, baseline), checkpoint.resolve(store, final)
        receipt_info, receipt = read(RECEIPT)
        if receipt != receipt_bytes(final, final_id):
            raise Fail("verify the recorded final checkpoint before producing its evidence page")
        witness = checkpoint.recorded(store, final_id, DISK_MARK)
        ignore, _ = read(".gitignore")
        git_project = checkpoint.is_git_project(project)

        def current():
            checkpoint.require_untracked_state(project)
            state_records.check_folder(project, parent, directory)
            for name, info in ((LEDGER, ledger_info), (RECEIPT, receipt_info), (".gitignore", ignore)):
                state_records.check_record(directory, name, info)
            if plan_info is not None:
                state_records.check_record(directory, PLAN, plan_info)
            if (checkpoint.resolve(store, final) != final_id or checkpoint.resolve(store, baseline) != base_id):
                raise Fail("a recorded checkpoint changed during evidence preparation")
            require_disk(witness, checkpoint.survey(project, store, git_project))

        current()
        before = checkpoint.tree_files(store, base_id)
        after = checkpoint.tree_files(store, final_id)

        def read_blob(oid):
            data = git(["cat-file", "blob", oid], store=store).stdout
            if blob_id(data, len(oid)) != oid:
                raise Fail("stored checkpoint contents differ from their recorded object ID")
            return data

        document = evidence_html(before, after, read_blob, baseline, final, outcome, names, scope=scope)
        if (not render_pdf.DOCTYPE.match(document) or render_pdf.PLACEHOLDER.search(document)
                or render_pdf.SCRIPT.search(document) or render_pdf.static_problems(document)):
            raise Fail("the measured evidence HTML failed the static document content policy")
        data = document.encode("utf-8")
        html_info, old = read(HTML)
        pdf_info, _ = read(PDF)
        current()
        if data != old:
            # Retire an old PDF first. Even an interruption cannot pair it with the new HTML.
            proposals = {PDF: (pdf_info, None)} if pdf_info else {}
            proposals[HTML] = (html_info, data)
            state_records.publish(project, parent, directory, proposals, ignore)
            pdf_info = None
        html_info, published = read(HTML)
        if published != data:
            raise Fail("the published evidence HTML changed during preparation")
        pdf = printed_bytes(project, data, names)
        current()
        state_records.check_record(directory, HTML, html_info)
        state_records.publish(project, parent, directory, {PDF: (pdf_info, pdf)}, ignore)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--name-map", help="absolute path to the owner-held private name map")
    args = parser.parse_args(argv)
    try:
        require_supported_platform()
        project = checkpoint.resolve_project(args.project)
        names = load_name_map(args.name_map, project)
        generate(project, names)
    except (Fail, OSError, RuntimeError, ValueError, PlatformRefusal) as error:
        reason = str(error) if not args.name_map else "confidential evidence refused; check the map, ledger, checkpoints and PDF renderer"
        print("Evidence page: NOT CREATED — " + reason, file=sys.stderr)
        if args.name_map and isinstance(error, PrintFailure):
            render_pdf.report_sandbox_hint(error.status)
        return 1
    print("Evidence page: " + HTML + " and " + PDF)
    return 0


if __name__ == "__main__":
    sys.exit(main())
