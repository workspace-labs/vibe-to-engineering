"""Exercise decisions in the shipped instructions. Agent obedience needs a separate exam."""
import hashlib
from pathlib import Path
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "SKILL.md"
HEADER = "| Decision | Observed facts (alternatives separated by commas) | Action | Instructions |"


def decision_rows(text):
    tables = text.split(HEADER + "\n")[1:]
    if not tables:
        raise ValueError("workflow decision table missing")
    rows = {}
    for table in tables:
        for line in table.splitlines()[1:]:
            if not line.startswith("|"):
                break
            decision, observed, action, instruction = (cell.strip() for cell in line.strip("|").split("|"))
            for fact in observed.split(", "):
                key = (decision, fact)
                if not fact or not action or key in rows:
                    raise ValueError("missing or ambiguous workflow decision")
                rows[key] = action, instruction
    return rows


class Decisions(unittest.TestCase):
    def setUp(self):
        self.skill = SKILL.read_text(encoding="utf-8")
        refs = SKILL.parent / "references"
        self.plan = (refs / "migration-plan.md").read_text(encoding="utf-8")
        self.recovery = (refs / "recovery.md").read_text(encoding="utf-8")
        self.checks = (refs / "supported-checks.md").read_text(encoding="utf-8")
        self.instructions = "\n".join((self.skill, self.plan, self.recovery, self.checks))
        self.rows = decision_rows(self.instructions)

    def expect(self, decision, action, *facts):
        for fact in facts:
            with self.subTest(decision=decision, fact=fact):
                self.assertEqual(self.rows.get((decision, fact), (None,))[0], action)

    def test_approval_is_specific_to_the_pending_step(self):
        self.expect("Approval", "Ask", "question", "comment", "silence", "other step")
        self.expect("Approval", "Take this step", "this step explicitly approved")
        self.expect("Phase boundary", "Wait", "blanket permission", "one phase approved")

    def test_scope_and_evidence_bound_a_diagnosis(self):
        self.expect("Scope", "Decline migration workflow", "feature", "bug fix", "small local refactor")
        self.expect("Scope", "Inspect", "whole-project structural review")
        self.expect("Inspection", "Report unknown", "unread", "inaccessible")
        self.expect("Standard", "Follow project decision", "conflicting local decision")
        self.expect("Diagnosis", "No finding", "layout preference only")
        self.expect("Verdict", "NO MIGRATION REQUIRED", "no findings", "minor findings only")
        self.expect("Verdict", "Apply the four-part verdict", "material structural finding")
        verdict = self.rows["Verdict", "material structural finding"][1]
        self.assertIn("references/engineering-standard.md §4 before design", verdict)
        self.assertIn("Design only when all four hold", verdict)
        self.assertIn("Otherwise report NO MIGRATION REQUIRED", verdict)
        self.expect("Standard", "Wait for owner", "documented choice causes evidenced harm")

    def test_inspection_classifies_inputs_before_any_broad_read(self):
        inspect = self.skill.split("## 1. INSPECT (read-only)", 1)[1].split("## 2.", 1)[0]
        self.assertIn("Before any content read, follow the privacy rules under Start here", inspect)
        start = self.skill.split("## Start here, every time", 1)[1].split("2. **Resume", 1)[0]
        self.assertLess(start.index("Open the first question"), start.index("privacy instructions first"))
        for rule in ("privacy instructions first", "Never batch a rules read with a content read",
                     "names and sizes only or ask", "out of tool output"):
            with self.subTest(rule=rule):
                self.assertIn(rule, start)

    def test_ledger_tree_abstraction_and_final_outcomes(self):
        self.expect("Resume", "Wait at next gate", "phase completed")
        self.expect("Resume", "Report break", "phase started but incomplete")
        self.expect("Tree", "Show complete tree", "full inventory requested")
        self.expect("Abstraction", "Withhold abstraction", "simpler alternative unexamined")
        self.expect("Abstraction", "Record decision", "evidenced C16 reason and simpler alternative insufficient")
        self.expect("Final review", "ALL GREEN", "all required checks passed and warnings closed")
        self.expect("Final review", "COMPLETE WITH APPROVED BASELINE FAILURES",
                    "approved baseline failures only", "approved failures and accepted gaps")
        self.expect("Final review", "COMPLETE WITH ACCEPTED VERIFICATION GAPS",
                    "accepted gaps and all required checks passed")
        self.expect("Final review", "AWAITING HUMAN APPROVAL", "blocking finding", "open warning")

    def test_two_failed_corrections_gate_the_same_phase_across_sessions(self):
        self.expect("CORRECT", "Offer an in-scope correction", "0 failed attempts", "1 failed attempt")
        self.expect("CORRECT", "Recommend STOP or named RESTORE and wait", "2 or more failed attempts")
        self.expect("Correction count", "Keep count", "new session", "different failure reason",
                    "RETRY MIGRATION of same phase", "revision leaves this phase's approach unchanged")
        self.expect("Correction count", "Record reset for this phase", "approved revision changes this phase's approach")
        section = self.recovery.split("## 8. When something breaks", 1)[1].split("## 9.", 1)[0]
        for text in ("current run and phase", "CORRECT failed: <failed-label>", "count each distinct attempt once",
                     "Corrections failed: n of 2", "Corrections reset: phase <n> — v<version> — <changed approach>",
                     "match each CORRECT approval with its failed result", "name the missing evidence and wait",
                     "do not offer or start another CORRECT"):
            with self.subTest(instruction=text):
                self.assertIn(text, section)
        self.assertIn("two failed CORRECT attempts in the same phase", self.skill.split("**ONE APPROVAL", 1)[0])

    def test_check_batch_stops_on_wrapper_or_record_failure_but_finishes_a_failed_baseline(self):
        self.expect("Check batch", "Mark remainder NOT RUN and report",
                    "wrapper 1", "wrapper 2", "wrapper 3", "missing record", "invalid record", "status mismatch")
        self.expect("Baseline check", "Record FAIL and continue", "wrapper 0 and nonzero child exit",
                    "wrapper 0 and child signal")
        self.assertIn("### Running a check batch", self.checks)
        section = self.checks.split("### Running a check batch", 1)[1].split("\n\n", 2)[1]
        for text in ("one check at a time", "emission.read_result(stderr)", "actual wrapper exit status",
                     "submit no further checks", "each remaining check", "N/A — NOT RUN", "never counts as a pass"):
            with self.subTest(instruction=text):
                self.assertIn(text, section)
        link = "](supported-checks.md#running-a-check-batch)"
        for start, end in (("## 6. CREATE", "## 7."), ("## 7. PHASE", "## 8."),
                           ("6. Do exactly the available transition", "**Restoring is never automatic."),
                           ("**Restoring is never automatic.", "## 9."), ("## 9. FINAL", "## Always")):
            with self.subTest(step=start):
                self.assertIn(link, self.recovery.split(start, 1)[1].split(end, 1)[0])

    def test_unreviewed_directive_changes_require_reconciliation(self):
        # Exact owner-facing instructions constrain the neighboring action label. This
        # is a deliberate editorial lock: it cannot interpret arbitrary natural language.
        # Multiple reviewed phrasings can carry the same action. Compare whole cells
        # so an appended contradictory instruction also requires review.
        reviewed = {
            ("Approval", "silence"): {
                "A question, a comment, silence, or approval of something else is not approval — ask.",
                "Ask for explicit approval of this step when the answer is absent, unclear or about a different step.",
            },
            ("Phase boundary", "blanket permission"): {
                'For either request, even if the human says "do all the phases", stop after each one and wait for the next approval.',
                "Wait at each phase boundary for the owner to approve the next step.",
            },
            ("Inspection", "unread"): {
                "Identify the part and the reason. Never judge what you did not read.",
            },
            ("Standard", "conflicting local decision"): {
                "Use the project's rules and decisions. They outrank this skill's standard.",
            },
            ("Diagnosis", "layout preference only"): {
                "Never make a finding because the tree differs from a preferred layout.",
            },
            ("Verdict", "no findings"): {
                "Give the evidenced verdict in section 2. Then stop. Write nothing.",
            },
        }
        for case, acceptable in reviewed.items():
            with self.subTest(case=case):
                self.assertIn(self.rows[case][1], acceptable)
        # These three directives live in frontmatter or in an existing workflow
        # step. A reversal that retains the old words still changes its whole line.
        for prefix, digest in {
            'description: "': "dcbf3cf034aba4f8e113afc02e810857200d44a03022958e845d65db3881a2ab",
            '- the current tree —': "412c657b5cc8db5ca0ab7aa246bad6d7eb032865817329e79d85aa1b3142e71d",
            '- for every abstraction you propose,': "23fb23a265c1503977cb73018d2719dd19922bced7ed21053f232a3f6a51ab51",
        }.items():
            with self.subTest(directive=prefix):
                lines = [line for line in self.instructions.splitlines() if line.startswith(prefix)]
                self.assertEqual(len(lines), 1)
                self.assertEqual(hashlib.sha256(lines[0].encode("utf-8")).hexdigest(), digest,
                                 "reconcile the full directive with its workflow decision")

    def test_rewording_and_ambiguous_rows(self):
        action = ("Phase boundary", "blanket permission")
        original = self.rows[action][1]
        alternative = "Wait at each phase boundary for the owner to approve the next step."
        self.assertEqual(decision_rows(self.instructions.replace(original, alternative))[action], ("Wait", alternative))
        duplicate = self.instructions.replace("| Approval | question,", "| Approval | silence, question,")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            decision_rows(duplicate)
