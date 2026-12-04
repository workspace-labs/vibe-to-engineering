"""Interpret the append-only ledger for an approved Migration Map."""
import re
from typing import NamedTuple, Optional

from gitrun import Fail
from plan_sections import PublicFormError
from project_state import STATE_DIR, project_file

SAFE_VERSION = re.compile(r"[A-Za-z0-9._-]+")
APPROVAL_EVENT = re.compile(r"PLAN APPROVED v(\S+)\Z")
FINAL_OUTCOMES = {
    "VIBE-TO-ENGINEERING — ALL GREEN": "All green",
    "VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES": "Complete with approved failures",
    "VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS": "Complete with accepted gaps",
}
PLAN_FINGERPRINT = re.compile(r" {0,3}(?:Plan fingerprint:\s*)?`?([0-9a-f]{40}|[0-9a-f]{64})`?", re.I)
PHASE_EVENT = re.compile(r"PHASE ([1-9]\d*) (STARTED|COMPLETE|FAILED)\Z")
PHASE_RESTORE = re.compile(r"(?:r[1-9]\d*-)?\d{2,}-phase-([1-9]\d*)\Z")
BASELINE_RESTORE = re.compile(r"(?:r[1-9]\d*-)?00-baseline(?:-checked)?\Z")
EVENT_STATE = {"STARTED": "Now", "COMPLETE": "Done", "FAILED": "Failed"}


def approved_map_name(version, run=1):
    if not isinstance(version, str) or not SAFE_VERSION.fullmatch(version):
        raise Fail("unsafe or missing approved plan version")
    prefix = "" if run == 1 else "r%d-" % run
    return "approved-map-%sv%s.json" % (prefix, version)


def unfenced_lines(lines):
    fence = None
    for index, line in enumerate(lines):
        start = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)", line)
        if start:
            mark, rest = start.groups()
            if fence is None:
                fence = mark
            elif mark.startswith(fence) and not rest.strip():
                fence = None
            continue
        if not fence:
            yield index, line


def ledger_headings(lines):
    for index, line in unfenced_lines(lines):
        heading = re.match(r"^ {0,3}##[ \t]+(.+?)\s*$", line)
        if heading:
            fields = heading[1].split(" — ", 3)
            # Final outcomes have an em dash inside the event name.
            outcome_start = 0 if fields[0] == "VIBE-TO-ENGINEERING" else 1
            outcome = " — ".join(fields[outcome_start:outcome_start + 2])
            if outcome in FINAL_OUTCOMES:
                yield index, outcome, " — ".join(fields[outcome_start + 2:])
            elif len(fields) >= 3:
                yield index, fields[1], " — ".join(fields[2:])
            elif len(fields) == 1:
                yield index, fields[0], ""


class LedgerProgress(NamedTuple):
    states: dict
    completions: dict
    stopped: bool
    plan_only: bool
    restored: bool
    started: bool
    outcome: Optional[str]
    run: int
    fingerprints: dict


def approval_runs(events):
    """Yield the first event, closing event (or end), and approvals for each run."""
    first, approvals = 0, []
    for index, (_, event, _) in enumerate(events):
        approval = APPROVAL_EVENT.fullmatch(event)
        if approval:
            approvals.append((index, approval[1]))
        elif event in FINAL_OUTCOMES or event == "MIGRATION STOPPED":
            if approvals:
                yield first, index, approvals
            first, approvals = index + 1, []
    if approvals:
        yield first, len(events), approvals


def warnings_at_run_start(lines, events, first):
    """Read preamble decisions. A STOP may precede new decisions; a final report owns its body."""
    start = events[first][0]
    if first == 0:
        start = 0
    elif events[first - 1][1] == "MIGRATION STOPPED":
        start = events[first - 1][0] + 1
    warnings = {}
    update_warnings(lines[start:events[first][0]], warnings)
    return warnings


def update_warnings(lines, warnings, *, finalized=False):
    """Decisions use the same behavior label until its covering check closes it."""
    gap_details = []
    baseline_failure = False
    for raw in lines:
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:]
        if finalized and line.startswith(("Verification Warning:", "Not verified (accepted by the owner):",
                                          "Still failing (approved at the baseline):")):
            raise Fail("ledger warning or exception follows the final outcome")
        if line.startswith("Verification Warning:"):
            match = re.fullmatch(r"Verification Warning: (OPEN|ACCEPTED BY OWNER|CLOSED) — (.+)", line)
            if not match:
                raise Fail("unrecognized verification warning decision")
            warnings[match[2]] = match[1]
        elif line.startswith("Not verified (accepted by the owner):"):
            gap_details.append(line[len("Not verified (accepted by the owner):"):].strip())
        elif line.startswith("Still failing (approved at the baseline):"):
            baseline_failure = True
    return gap_details, baseline_failure


def final_status(event, warnings, accepted_detail, baseline_failure):
    if "OPEN" in warnings.values():
        raise Fail("final outcome has an open verification warning")
    status = FINAL_OUTCOMES[event]
    accepted = accepted_detail or "ACCEPTED BY OWNER" in warnings.values() or status == "Complete with accepted gaps"
    failures = baseline_failure or status == "Complete with approved failures"
    if failures and accepted:
        return "Complete with approved failures and accepted gaps"
    if failures:
        return "Complete with approved failures"
    if accepted:
        return "Complete with accepted gaps"
    return status


def advance_phase(states, number, action):
    next_phase = next((n for n, state in states.items() if state != "Done"), None)
    if number != next_phase:
        raise Fail("phase order: Phase %d cannot advance before its turn" % number)
    if action == "STARTED" and states[number] != "Waiting":
        raise Fail("Phase %d already started; record a correction or restore first" % number)
    states[number] = EVENT_STATE[action]


class NoMatchingApproval(Fail):
    """There is no applicable approval for the requested plan or run."""


def current_approval(ledger, version, fingerprint, *, require_open=False):
    """Match the latest approval by fingerprint and, when supplied, visible version."""
    lines = ledger.splitlines()
    events = list(ledger_headings(lines))
    last = None
    for run, (run_start, end, approvals) in enumerate(approval_runs(events), 1):
        boundary = events[run_start - 1][0] + 1 if run_start else 0
        fingerprints = {}
        for last, approved_version in approvals:
            line = events[last][0]
            if approved_version in fingerprints:
                raise Fail("ledger repeats a plan version in the same run")
            # Only the last presented plan fingerprint in this approval interval applies.
            recorded = [m[1] for _, row in unfenced_lines(lines[boundary:line])
                        if (m := PLAN_FINGERPRINT.fullmatch(row.rstrip()))]
            fingerprints[approved_version] = recorded[-1] if recorded else None
            boundary = line + 1
    if last is None or (version is not None and version != approved_version):
        raise NoMatchingApproval("map version does not match the current approval")
    if fingerprints[approved_version] != fingerprint:
        raise NoMatchingApproval("ledger has no matching approved plan fingerprint before the current approval")
    if require_open and end < len(events):
        raise NoMatchingApproval("the approved migration has ended; a new run requires its own approval")
    return lines, events, run, run_start, last, fingerprints


PRESENTATION = "Plan presentation: "
APPROVED_PRESENTATION = "Approved presentation: "
PLAN_PDF = "Engineering-Migration-Plan.pdf"


def pending_presentation(ledger):
    previous = ledger or b""
    separator = b"\n" if previous and not previous.endswith(b"\n") else b""
    return previous + separator + b"Plan presentation: pending\n"


def check_presentation(project, lines, fingerprint, token, *, approved_line=None):
    """Match the agent's presentation receipt to the actual documents and its approval."""
    import hashlib

    # These lines are reserved to the publisher, including inside an unfinished owner note.
    records = [(index, row[len(PRESENTATION):].split()) for index, row in enumerate(lines)
               if row.startswith(PRESENTATION)]
    if not records:
        raise Fail("Present this plan again before recording or using its approval.")
    index, fields = records[-1]
    if (len(fields) != 3 or not re.fullmatch(r"[0-9a-f]{32}", token or "")
            or fields[:2] != [token, fingerprint]
            or (approved_line is not None and index >= approved_line)):
        raise Fail("The plan presentation changed. Show the current document and ask for approval again.")
    if fields[2] != "html-only":
        recovery = "Put the original approved PDF back, or publish the next plan version for approval."
        try:
            with project_file(project, (STATE_DIR, PLAN_PDF)) as source:
                actual = hashlib.sha256(source.read()).hexdigest()
        except OSError as error:
            if approved_line is not None:
                raise PublicFormError("The approved PDF is unavailable. " + recovery) from error
            raise Fail("The presented PDF is unavailable. Present the plan again.") from error
        if actual != fields[2]:
            if approved_line is not None:
                raise PublicFormError("The approved PDF changed. " + recovery)
            raise Fail("The presented PDF changed. Present the plan again.")


def check_approved_presentation(project, ledger, version, fingerprint, *, require_open=False):
    lines, events, _, _, approved, _ = current_approval(ledger, version, fingerprint, require_open=require_open)
    line = events[approved][0]
    token = lines[line + 1] if line + 1 < len(lines) else ""
    if not token.startswith(APPROVED_PRESENTATION):
        raise NoMatchingApproval("Present this plan again and record the owner's approval of that document.")
    check_presentation(project, lines, fingerprint, token[len(APPROVED_PRESENTATION):], approved_line=line)


def phase_states(ledger, version, fingerprint, numbers):
    lines, events, run, run_start, last, fingerprints = current_approval(ledger, version, fingerprint)
    states = dict.fromkeys(numbers, "Waiting")
    if list(states) != sorted(states):
        raise Fail("phase order: plan phase numbers must be ascending")
    completions, active_version, outcome = {}, None, None
    stopped = restored = started = False
    warnings = warnings_at_run_start(lines, events, run_start)
    plan_only = events[last][2] == "PLAN ONLY"
    for index in range(run_start, len(events)):
        line, event, _ = events[index]
        end = events[index + 1][0] if index + 1 < len(events) else len(lines)
        accepted_detail, baseline_failure = update_warnings(lines[line + 1:end], warnings, finalized=outcome is not None)
        phase = PHASE_EVENT.fullmatch(event)
        approved = APPROVAL_EVENT.fullmatch(event)
        restore = event == "RESTORED" or event.startswith("RESTORED ")
        if outcome is not None and (phase or restore or event in FINAL_OUTCOMES or event == "MIGRATION STOPPED"):
            raise Fail("ledger event %s follows the final outcome" % event)
        if stopped and (phase or event in FINAL_OUTCOMES):
            raise Fail("ledger event %s follows MIGRATION STOPPED without a new approval" % event)
        if (phase or restore) and active_version is None:
            raise Fail("ledger event %s has no active plan approval" % event)
        if approved:
            active_version = approved[1]
        elif phase:
            number = int(phase[1])
            started |= phase[2] == "STARTED"
            if number not in states:
                if index < last:
                    continue
                raise Fail("ledger event names a phase absent from the plan: %s" % number)
            advance_phase(states, number, phase[2])
            if phase[2] == "COMPLETE":
                completions[number] = active_version
            restored = False
            if index > last:
                plan_only = False
        elif event == "MIGRATION STOPPED":
            stopped = True
        elif event in FINAL_OUTCOMES and index > last:
            unfinished = ["Phase %d is %s" % (number, state) for number, state in states.items() if state != "Done"]
            if unfinished:
                raise Fail("final outcome requires every phase to be Done (%s)" % ", ".join(unfinished))
            outcome = final_status(event, warnings, accepted_detail, baseline_failure)
        elif restore:
            label = event[len("RESTORED "):]
            saved_phase = PHASE_RESTORE.fullmatch(label)
            if BASELINE_RESTORE.fullmatch(label):
                cutoff = 0
            elif saved_phase:
                cutoff = int(saved_phase[1])
            else:
                raise Fail("unknown restore label: %s" % label)
            for number in states:
                if number > cutoff:
                    states[number] = "Waiting"
            restored = True
            if index > last:
                plan_only = False
    return LedgerProgress(states, completions, stopped, plan_only, restored, started, outcome, run, fingerprints)
