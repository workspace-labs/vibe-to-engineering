"""Portable integrity checks for the offline engineering-standard snapshot.

These checks validate package provenance, completeness and discoverability. They do
not claim that an agent obeys an approval gate; that needs a separate workflow exam.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "vibe-to-engineering"
BUNDLE = SKILL / "references" / "build-standard"
COMMIT = "9c9f1079c66f8e417fffe7d2f987293aa256d128"
VERSION = "1.22.0"
REPOSITORY = "https://github.com/workspace-labs/software-engineering-build-standard"
UPSTREAM_SKILL = "skills/software-engineering-build-standard/"
GUIDES = {
    "architecture-and-boundaries.md", "backend.md", "coverage-and-evidence.md",
    "data-state-and-runtime.md", "frontend.md", "layout-map.md",
    "platform-services.md", "repository-and-delivery.md", "review-and-completion.md",
    "team-and-lifecycle.md",
}
TREES = {
    "ai-service.md", "api-backend.md", "cli-tool.md", "data-pipeline.md",
    "desktop-app.md", "library.md", "mobile-app.md", "monorepo.md",
    "webapp.md", "website.md",
}
EXPECTED_FILES = ({"standard.md", "LICENSE"}
                  | {"references/" + name for name in GUIDES}
                  | {"references/trees/" + name for name in TREES | {"README.md"}})
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\n]+)\)")
# SHA-256 of each governed passage (StandardAlignment.governed_blocks).
LOCKS = {
    "plan: old or partial proof": "ab9d3e12b1d600ae3628eb779426cf4d9b34f30009956efd90f1cfc8ee54ff4b",
    "skill: restored report": "a7a824eb64b07d0f5087511e4f3addea4f4b07779bd91fbf09caf7f7081a5cd7",
    "skill: baseline failure of a covering check": "4dcf4808c5b2b6cecddc68820f13e2bdeb5275e8b1ff9afc44ee09d47faeeaea",
    "form: every-file rows": "e591eee79c7c51b5394cd8dda3b39326f9c7eb170ec31e7adccf1255b60fbad4",
    "form: check rows": "31b603a9cbef514d2ea79073665925653d7869bf1ee47d72ec2e904c6a8e6ec6",
    "plan: review candidates": "4caa1728fea986a6f98dea6b58a0e46efc4b30cd6f8639e7b800016cf2d9eeb1",
    "skill: resume": "f760150f3577b8a500540c65d000ca0f149d5bc5f6db1df61c1f59b8f4d40c72",
    "skill: status lines": "84ebd5d68a2f82e7313c97f5b903f1a4dc4b41b6cb286218eacf70d6566ae93c",
    "skill: before -> after rows": "1f55ec5b455fb339d9fbec40a33670b53da320f532b5c8528aff2f8dc3fb2821",
    "skill: plan gate": "a149fac7b7f0421b41078384c0ed863caa07974e3e60262fdb1375dcee3ae29c",
    "skill: baseline gate": "eab6ded76fd87ca94ea6d27dd9dc24ef6260901c1faeb36b997bdaa54a5da4f7",
    "skill: phase precondition": "232329f7be05ec89a648445bfffbcdc6a57597c40a8359047c7c474a87222b26",
    "skill: phase report": "12a2233f5273a52d3f32468faa72f9d26d9541254e9aed6df876c37bb85042bb",
    "skill: failed report": "50fee596680331e9bed0d0e52fbc931d921046a1087df6b72cd6b605f5721ba2",
    "skill: final review": "0af62ff7e3ca3fc3d21ece589657f33ce8be7cf1b40661a2b232b61060c72690",
    "skill: evidence rule": "e085f5bfd7f0c8cb0dda53295ca914ee98497fa4cb58bc0a67662b333ead33a6",
    "criteria: C12": "a958460772f59f5eb89e2e6dd3d610a8d2f1e4b22f15588ff2211fdc7267baae",
    "criteria: C16": "d55f02acf0414d638cec7fcc5345475c2b408a8bf1252814b52fcb7ee678a9b9",
    "router: file size": "ab76af3467d595bfd7d7f4dbd64df2211f4d5b76f96d8e9a0e366be2a3692fc0",
    "router: maintenance": "1b97c9ae23eed84a542733b179084cd2c025e6ee85343ebd0bb5fc242043667f",
}


class StandardAlignment(unittest.TestCase):
    def manifest(self):
        path = BUNDLE / "source.json"
        self.assertTrue(path.is_file(), "the offline standard snapshot manifest is missing")
        for directory in (SKILL / "references", BUNDLE):
            self.assertFalse(directory.is_symlink(), "a snapshot directory must not be a symlink")
        self.assertFalse(path.is_symlink(), "the snapshot manifest must not be a symlink")
        self.assertIn(SKILL.resolve(), BUNDLE.resolve().parents)
        return json.loads(path.read_text(encoding="utf-8"))

    def local_links(self, source, *, check_same_document=False):
        """Check real Markdown targets component by component, even on a case-folding disk."""
        targets = set()
        text = source.read_text(encoding="utf-8")
        for raw in LINK.findall(text):
            address = raw.strip().strip("<>")
            parsed = urlsplit(address)
            if parsed.scheme or parsed.netloc:
                continue
            if not parsed.path:
                if check_same_document and parsed.fragment:
                    self.assertIn(unquote(parsed.fragment), self.anchors(source),
                                  "%s: no such heading for %s" % (source, raw))
                continue
            relative = unquote(parsed.path)
            self.assertNotIn("\\", relative, str(source))
            self.assertFalse(PurePosixPath(relative).is_absolute(), str(source))
            candidate = source.parent
            for part in PurePosixPath(relative).parts:
                if part == "..":
                    candidate = candidate.parent
                elif part != ".":
                    self.assertTrue(candidate.is_dir(), "%s: missing parent for %s" % (source, raw))
                    self.assertIn(part, {p.name for p in candidate.iterdir()},
                                  "%s: missing or incorrectly capitalized link %s" % (source, raw))
                    candidate = candidate / part
                self.assertFalse(candidate.is_symlink(), "%s: linked target %s" % (source, raw))
                self.assertTrue(candidate.resolve() == SKILL.resolve()
                                or SKILL.resolve() in candidate.resolve().parents,
                                "%s: link escapes the installable skill: %s" % (source, raw))
            targets.add(candidate.resolve())
            if parsed.fragment and candidate.suffix == ".md":
                self.assertIn(unquote(parsed.fragment), self.anchors(candidate),
                              "%s: no such heading for %s" % (source, raw))
        return targets

    def anchors(self, document):
        """GitHub-style anchors of a Markdown document's headings (fenced examples excluded)."""
        found, fenced = set(), False
        for line in document.read_text(encoding="utf-8").splitlines():
            if line.startswith("```"):
                fenced = not fenced
            match = None if fenced else re.match(r"#{1,6} +(.*?)\s*$", line)
            if match:
                slug = re.sub(r"[^\w\- ]", "", match.group(1).lower()).replace(" ", "-")
                found.add(slug)
        return found

    def test_snapshot_records_the_known_upstream_revision_and_version(self):
        manifest = self.manifest()
        self.assertEqual(manifest["schemaVersion"], 2)
        self.assertEqual(manifest["repository"], REPOSITORY)
        self.assertEqual(manifest["commit"], COMMIT)
        self.assertEqual(manifest["version"], VERSION)
        text = (BUNDLE / "standard.md").read_text(encoding="utf-8")
        versions = re.findall(r"(?m)^Standard version: (\d+\.\d+\.\d+)$", text)
        self.assertEqual(versions, [manifest["version"]])

    def test_new_plan_guides_use_current_basis_and_preserve_earlier_approvals(self):
        for path in (ROOT / "README.md", SKILL / "SKILL.md", SKILL / "references/engineering-standard.md",
                     SKILL / "references/standard-alignment.md", ROOT / "tests/behavioral-cases.md"):
            with self.subTest(path=path.name):
                self.assertIn(VERSION, path.read_text(encoding="utf-8"))
        router = (SKILL / "references/standard-alignment.md").read_text(encoding="utf-8")
        self.assertIn(COMMIT, router)
        self.assertIn("already approved under an older bundle keeps its recorded basis", router)
        self.assertIn("stop and propose a revised plan", router)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("offer of a vibe assessment is already answered", skill)
        self.assertIn("[vibe's four-part verdict](references/engineering-standard.md#4-severity-and-the-verdict-rule)", skill)

    def test_manifest_accounts_for_every_bundled_file_and_all_project_families(self):
        manifest = self.manifest()
        self.assertEqual(set(manifest["files"]), EXPECTED_FILES)
        actual = set()
        for path in BUNDLE.rglob("*"):
            self.assertFalse(path.is_symlink(), "a bundled reference must not be a symlink: %s" % path)
            self.assertTrue(path.is_dir() or path.is_file(), "nonregular bundled resource: %s" % path)
            if path.is_file():
                actual.add(path.relative_to(BUNDLE).as_posix())
        self.assertEqual(actual, EXPECTED_FILES | {"source.json"})

    def test_snapshot_bytes_match_the_manifest_and_source_paths(self):
        for relative, entry in self.manifest()["files"].items():
            with self.subTest(file=relative):
                path = PurePosixPath(relative)
                self.assertFalse(path.is_absolute())
                self.assertNotIn("..", path.parts)
                self.assertNotIn("\\", relative)
                self.assertEqual(path.as_posix(), relative)
                destination = BUNDLE / relative
                self.assertTrue(destination.is_file(), relative)
                self.assertFalse(destination.is_symlink(), relative)
                self.assertIn(BUNDLE.resolve(), destination.resolve().parents)
                upstream = ("LICENSE" if relative == "LICENSE" else UPSTREAM_SKILL
                            + ("SKILL.md" if relative == "standard.md" else relative))
                self.assertEqual(entry["upstream_path"], upstream)
                self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")
                data = destination.read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                # Provenance: undoing the one recorded link rewrite gives the upstream bytes back.
                rewrite = self.manifest()["link_rewrite"]
                self.assertEqual((rewrite["from"], rewrite["to"]), ("](../SKILL.md", "](../standard.md"))
                self.assertNotIn(rewrite["from"].encode(), data, "a bundled link to a missing SKILL.md")
                if "upstream_sha256" in entry:
                    self.assertRegex(relative, r"^references/[^/]+\.md$")
                    self.assertIn(rewrite["to"].encode(), data)
                    upstream_bytes = data.replace(rewrite["to"].encode(), rewrite["from"].encode())
                    self.assertEqual(hashlib.sha256(upstream_bytes).hexdigest(), entry["upstream_sha256"])
                    self.assertNotEqual(entry["upstream_sha256"], entry["sha256"])
                else:
                    self.assertNotIn(rewrite["to"].encode(), data, "an unrecorded rewrite")

    def test_the_snapshot_is_self_contained_with_case_correct_markdown_links(self):
        self.manifest()
        for source in sorted(BUNDLE.rglob("*.md")):
            with self.subTest(source=source.relative_to(BUNDLE)):
                self.local_links(source)

    def test_alignment_router_exposes_the_standard_layout_and_tree_chooser(self):
        source = SKILL / "references" / "standard-alignment.md"
        self.assertTrue(source.is_file(), "the migration-to-standard routing reference is missing")
        targets = self.local_links(source)
        for relative in ("standard.md", "references/layout-map.md", "references/trees/README.md"):
            self.assertIn((BUNDLE / relative).resolve(), targets,
                          "the alignment router must link the installable offline reference: " + relative)

    def test_workflow_index_links_each_stage_to_its_instructions(self):
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        index = entry.split("## Read before each stage", 1)[1].split("\n## ", 1)[0]
        for stage, target in (
            ("3. Design", "migration-plan.md#3-design-target-architecture-read-only"),
            ("4. Plan", "migration-plan.md#4-create-migration-plan"),
            ("5. Print", "migration-plan.md#5-generate-pdf-then-stop"),
            ("Plan approved", "migration-plan.md#the-migration-map"),
            ("6. Backup", "recovery.md#6-create--verify-backup"),
            ("7. Each phase", "recovery.md#7-phase-n--one-per-approval"),
            ("8. Break", "recovery.md#8-when-something-breaks"),
            ("9. Final review", "recovery.md#9-final-review"),
        ):
            row = next((line for line in index.splitlines() if line.startswith("| " + stage)), "")
            self.assertIn("](references/" + target + ")", row)
        for path in ("SKILL.md", "references/migration-plan.md", "references/recovery.md",
                     "references/supported-checks.md", "references/engineering-standard.md"):
            with self.subTest(path=path):
                self.local_links(SKILL / path, check_same_document=True)

    def test_the_snapshot_cannot_be_discovered_as_a_second_agent_skill(self):
        self.assertEqual(list(SKILL.rglob("SKILL.md")), [SKILL / "SKILL.md"])
        self.assertFalse(any(BUNDLE.rglob("openai.yaml")), "do not bundle a second skill's UI metadata")

    def test_plan_form_records_its_standard_and_project_specific_choices(self):
        template = (SKILL / "assets" / "plan-template.html").read_text(encoding="utf-8")
        for field in ("STANDARD_VERSION", "STANDARD_COMMIT", "PROJECT_TYPE", "TREE_GUIDES",
                      "STANDARD_DECISIONS", "PROJECT_RULES"):
            with self.subTest(field=field):
                self.assertTrue("{{" + field + "}}" in template, "missing plan form field: " + field)
        # The filled form must identify the approved plan independently of the standard version.
        self.assertIn("{{PLAN_VERSION}}", template)

    def own_instructions(self):
        """This skill's own instruction text, the bundled standard excluded."""
        files = [SKILL / "SKILL.md", SKILL / "assets" / "plan-template.html"]
        files += sorted((SKILL / "references").glob("*.md"))
        return {path.relative_to(SKILL).as_posix(): path.read_text(encoding="utf-8") for path in files}

    def bundled_alarms(self):
        guide = (BUNDLE / "references" / "architecture-and-boundaries.md").read_text(encoding="utf-8")
        section = re.search(r"(?ms)^## §7 Prevent God files\n(.*?)(?=^## )", guide).group(1)
        self.assertIn("### File-size alarms", section, "the bundled §7 must carry the alarms")
        review = re.search(r"(?m)^\| (\d+) to \d+ lines \| Review \|", section)
        reason = re.search(r"(?m)^\| Over ([\d,]+) lines \| Written reason \|", section)
        self.assertTrue(review and reason, "the bundled §7 needs its review and written-reason rows")
        return review.group(1), reason.group(1)

    def governed_blocks(self):
        """The passages whose exact wording carries the size and warning rules."""
        own = self.own_instructions()
        skill, plan = own["SKILL.md"], own["references/migration-plan.md"]
        recovery = own["references/recovery.md"]

        def between(text, start, end):
            self.assertEqual(text.count(start), 1, "governed passage missing or repeated: " + start)
            begin = text.index(start)
            return text[begin:text.index(end, begin)]

        return {
            "plan: old or partial proof": between(plan, "**Warn when the proof is old", "**Thin safety net?**"),
            "plan: review candidates": between(plan, "**Review candidates:**", "\n"),
            "skill: resume": between(skill, "2. **Resume if a migration exists.**", "\n"),
            "skill: status lines": between(skill, "## Status lines", "\n## "),
            "skill: before -> after rows": between(plan, "Produce the CURRENT TREE", "\n"),
            "skill: plan gate": between(plan, "Define the checks that prove the application still works", "\n"),
            "skill: baseline gate": between(recovery, "Before step 1, the ledger holds", "\n"),
            "skill: phase precondition": between(recovery, "- no open `VERIFICATION WARNING`", "\n"),
            "skill: phase report": between(recovery, "While any verification warning is open or accepted", "\n"),
            "skill: failed report": between(recovery, "Open and accepted verification warnings appear", "\n"),
            "skill: restored report": between(recovery, "Verification warnings that are still open or accepted", "\n"),
            "skill: baseline failure of a covering check": between(
                recovery, "When a failing check is the covering check of a verification warning", "\n"),
            "form: every-file rows": between(own["assets/plan-template.html"],
                                             "<!-- repeat: one row per file, grouped by folder.", "<!-- /repeat -->"),
            "form: check rows": between(own["assets/plan-template.html"],
                                        "<!-- repeat: one row per check", "<!-- /repeat -->"),
            "skill: final review": between(recovery, "6. Verification warnings come before the final checkpoint",
                                           "Follow the outcome with"),
            "skill: evidence rule": between(skill, "- **Evidence:** every PASS rests", "\n"),
            "criteria: C12": between(own["references/engineering-standard.md"],
                                     "### C12 Oversized multi-responsibility modules", "\n### "),
            "criteria: C16": between(own["references/engineering-standard.md"],
                                     "### C16 Overengineering risk", "\n## "),
            "router: file size": between(own["references/standard-alignment.md"],
                                         "## File size has one home", "\n## "),
            "router: maintenance": between(own["references/standard-alignment.md"],
                                           "## Maintaining this bundle", "A migration already approved"),
        }

    def test_governed_wording_changes_only_on_purpose(self):
        """A reversal that keeps the listed phrases still changes these bytes.

        After a deliberate, reviewed change to a passage, replace its fingerprint here.
        """
        for name, text in self.governed_blocks().items():
            with self.subTest(passage=name):
                self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), LOCKS.get(name),
                                 "governed wording changed: review it, then update LOCKS")
        self.assertEqual(set(LOCKS), set(self.governed_blocks()))

    def file_size_route(self):
        text = self.own_instructions()["references/standard-alignment.md"]
        return text.split("## File size has one home", 1)[1].split("\n## ", 1)[0]

    def test_file_size_numbers_live_only_in_the_bundled_standard(self):
        self.assertEqual(self.bundled_alarms(), ("400", "1,000"))
        for name, text in self.own_instructions().items():
            with self.subTest(file=name):
                self.assertNotRegex(text, r"(?i)(?<![\d,.])(?:\d{1,3}(?:[, ]\d{3})+|\d{3,}|\d+k)[ -]?(?:lines?|loc)\b")
        self.assertIn("build-standard/references/architecture-and-boundaries.md#file-size-alarms",
                      self.file_size_route())

    def test_file_table_marks_only_reviews_due_under_section_seven(self):
        own = self.own_instructions()
        self.assertIn("Use bundled §7 to decide which files need a review", own["references/migration-plan.md"])
        self.assertIn("Confirm each file-size review decision against the finished files", own["references/recovery.md"])
        plan = own["references/migration-plan.md"]
        rule = plan.split("**Review candidates:**", 1)[1].split("\n\n", 1)[0]
        self.assertIn("Keep the measurements and estimates for every file", rule)
        self.assertIn("standard-alignment.md#file-size-has-one-home", rule)
        self.assertIn("Only where a review is due, mark the row `review candidate`", rule)
        self.assertIn("Recheck the decision against the finished file", rule)
        form = own["assets/plan-template.html"]
        files = form.split('<section class="sheet" id="files">')[1].split("</section>")[0]
        self.assertEqual(form.count("review candidate"), 1)
        self.assertIn('When §7 calls for a review, begin Holds after with "review candidate"', files)
        self.assertNotRegex(form, r"(?i)\bsplit any\b|\bmust be split\b|\balways split\b")
        criteria = own["references/engineering-standard.md"]
        self.assertIn("When §7 calls for a review, trace the jobs and their callers", criteria)
        self.assertNotIn("for the largest and most-imported files, list the kinds of work", criteria)
        self.assertIn("Size alone is never a finding.", criteria)
        never = criteria.split("## 6. What is never a finding")[1].split("\n## ")[0]
        self.assertIn("- File size alone.", never)

    # These scenarios check the published decisions an agent reads. They do not
    # infer responsibilities from source files or claim that an agent followed them.
    def test_800_line_manual_is_counted_and_exempt(self):
        route = self.file_size_route()
        self.assertIn("Keep measuring and estimating every file that can be counted", route)
        self.assertIn("Documents, generated files, lockfiles and pure data stay in the inventory "
                      "and are exempt from this review", route)

    def test_finished_400_line_module_with_second_job_gets_review(self):
        self.assertEqual(self.bundled_alarms()[0], "400")
        route = self.file_size_route()
        self.assertIn("Use the finished size", route)
        self.assertIn("From §7’s review band onward, list the jobs with line ranges when the change "
                      "adds a job, materially grows the file or reveals a dependency that affects the work", route)
        self.assertIn("Check a new file when finished", route)

    def test_unchanged_long_move_keeps_valid_review(self):
        route = self.file_size_route()
        self.assertIn("Moving a file intact with the same jobs and dependencies does not trigger a review", route)
        self.assertIn("An earlier review still holds if the file only grew within the same job", route)

    def test_first_crossing_of_1000_needs_a_durable_reason_even_after_review(self):
        self.assertEqual(self.bundled_alarms()[1], "1,000")
        route = self.file_size_route()
        self.assertIn("At the first crossing of §7’s written-reason threshold, even a previously "
                      "reviewed file needs a reason to stay whole", route)
        self.assertIn("at the top of the file or, if it cannot take comments, in the existing "
                      "plan, debt register or handoff", route)

    def test_conflicting_file_count_or_size_goes_back_to_owner_before_editing(self):
        route = self.file_size_route()
        self.assertIn("If a requested file count or size would separate the wrong jobs, stop before editing", route)
        self.assertIn("Show the requested limit, the jobs and their line ranges, and how you recommend "
                      "grouping them. Wait for the owner’s decision", route)

    def test_old_or_partial_verification_results_get_a_warning(self):
        own = self.own_instructions()
        plan = own["references/migration-plan.md"]
        section = plan.split("## 3. Verification: proving behavior is preserved")[1].split("\n## ")[0]
        for words in ("- **Old:**", "- **Does not cover:**",
                      "a page reload but never with a full restart",
                      "`VERIFICATION WARNING — <what is old or not covered> — <what the plan changes there> — "
                      "<the check that would close it>`",
                      "not a failure and never a pass", "never called verified",
                      "The human decides"):
            with self.subTest(words=words):
                self.assertIn(words, section)
        skill = own["SKILL.md"]
        planning = plan.split("## 4. CREATE MIGRATION PLAN")[1].split("\n## ")[0]
        self.assertIn("`VERIFICATION WARNING`", planning)
        always = skill.split("\n## Always")[1]
        self.assertIn("is a `VERIFICATION WARNING`, never a PASS", always)
        # In the form, the warning rows belong to the checks table of "Verification and recovery".
        form = own["assets/plan-template.html"]
        self.assertEqual(form.count("VERIFICATION WARNING"), 1)
        heading = form.index("</span>Verification and recovery</h2>")
        checks = form[heading:form.index("</table>", heading)]
        self.assertIn("Add one row per VERIFICATION WARNING: what is old or not covered, and the check "
                      "that would close it. -->\n        <tr><td>{{CHECK_NAME}}</td>", checks)

    def test_a_warning_stays_visible_in_every_report_and_an_accepted_gap_is_never_all_green(self):
        own = self.own_instructions()
        plan = own["references/migration-plan.md"]
        section = plan.split("## 3. Verification: proving behavior is preserved")[1].split("\n## ")[0]
        for words in ("- **Open** —", "- **Closed** —", "- **Accepted** —",
                      "planning stays read-only and runs nothing to close them",
                      "An approval that does not answer an open warning does not accept its gap",
                      "No phase that changes the behavior a warning names starts while it is open",
                      "Only that fresh run closes a warning",
                      "acceptance is permission to continue, never a pass",
                      "Before presenting the plan, and again in every phase report and the final review",
                      "Run the check again where this stage allows it; otherwise warn.",
                      "it stands in the plan's summary and its Verification and recovery section and in every report",
                      "Authorizing a check never accepts the gap, and accepting the gap never authorizes a check.",
                      "Every phase report, a failed one and a `RESTORED` report included, carries one "
                      "`Verification Warning` line "
                      "per open or accepted warning",
                      "`COMPLETE WITH APPROVED BASELINE FAILURES` with its `Not verified` lines — never as ALL GREEN"):
            with self.subTest(words=words):
                self.assertIn(words, section)
        skill = own["SKILL.md"]
        recovery = own["references/recovery.md"]
        phase = recovery.split("## 7. PHASE n")[1].split("\n## ")[0]
        for words in ("no open `VERIFICATION WARNING` names behavior this phase changes",
                      "`Verification Warning: OPEN — <what is not covered>`",
                      "`Verification Warning: ACCEPTED BY OWNER — <what is not covered>`",
                      "Passing checks never remove such a line"):
            with self.subTest(words=words):
                self.assertIn(words, phase)
        final = recovery.split("## 9. FINAL REVIEW")[1].split("\n## ")[0]
        for words in ("ALL GREEN also needs every verification warning closed by a fresh run of its check",
                      "An open warning gets no outcome",
                      "VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS\n"
                      "Not verified (accepted by the owner): <behavior> — <the check that would close it>",
                      "An accepted gap is never ALL GREEN, however many checks pass."):
            with self.subTest(words=words):
                self.assertIn(words, final)
        self.assertIn("Approving the plan does not accept an open warning unless the human's approval says so",
                      plan.split("## 4. CREATE MIGRATION PLAN")[1].split("\n## ")[0])
        # The decision comes before the one final checkpoint, and a later session knows the outcome.
        self.assertLess(final.index("6. Verification warnings come before the final checkpoint"),
                        final.index("`checkpoint.py create NN-final`"))
        self.assertEqual(final.count("checkpoint.py create NN-final"), 1)
        for words in ("If one is open, create no checkpoint", "On resume, continue at this step",
                      "once, after every warning is closed or accepted",
                      "VIBE-TO-ENGINEERING — COMPLETE WITH APPROVED BASELINE FAILURES\n"
                      "Still failing (approved at the baseline): <check> — <numbers now> (baseline: <numbers>)\n"
                      "Not verified (accepted by the owner): <behavior> — <the check that would close it>",
                      "Never leave out either kind of line."):
            with self.subTest(words=words):
                self.assertIn(words, final)
        start = skill.split("## Start here, every time")[1].split("\n## ")[0]
        self.assertIn("(ALL GREEN, COMPLETE WITH APPROVED BASELINE FAILURES, or COMPLETE WITH ACCEPTED "
                      "VERIFICATION GAPS) or MIGRATION STOPPED, that migration is over", start)
        self.assertIn("- `VIBE-TO-ENGINEERING — COMPLETE WITH ACCEPTED VERIFICATION GAPS` (section 9)",
                      skill.split("## Status lines")[1].split("\n## ")[0])
        baseline = recovery.split("## 6. CREATE + VERIFY BACKUP")[1].split("\n## ")[0]
        self.assertLess(baseline.index("Before step 1, the ledger holds an answer for every verification warning"),
                        baseline.index("1. `checkpoint.py create 00-baseline`"))
        self.assertIn("If one has no answer, create nothing", baseline)
        failed = recovery.split("## 8. When something breaks")[1].split("\n## ")[0]
        self.assertIn("one `Verification Warning:` line each, above `Proposed action`", failed)
        self.assertIn("A failure neither closes nor accepts a warning.", failed)
        restored = failed.split("RESTORED <label>\n")[1]
        for words in ("one `Verification Warning:` line each, above `Phase n: NOT COMPLETE`",
                      "A restore neither closes nor accepts a warning, and listing one is not an approval to retry."):
            with self.subTest(words=words):
                self.assertIn(words, restored)
        # A covering check that fails at the baseline: approved continuation has a path, the failure stays visible.
        for words in ("and leaves its warning open",
                      "the stop report names that warning beside it",
                      "Continuing then needs the human's words on the warning as well",
                      "`ACCEPTED BY OWNER — covering check fails at the baseline`",
                      "the phase that changes that behavior may start",
                      "Without them the warning stays open and blocks that phase — ask",
                      "Report what the owner actually decided.",
                      # the two report states: open until explicitly accepted
                      "While the warning is open, every report shows the check's real `FAIL` with its numbers "
                      "and `Verification Warning: OPEN`.",
                      "Only after the owner's explicit acceptance do reports show "
                      "`Verification Warning: ACCEPTED BY OWNER`",
                      "only then does the final outcome carry a `Not verified` line for it, beside the check's "
                      "`Still failing` line",
                      "Write `FAIL — no new failures` only for a later run that matches the approved baseline "
                      "failure; the baseline run itself is `FAIL`.",
                      "Only a later fresh pass of that check closes the warning."):
            with self.subTest(words=words):
                self.assertIn(words, baseline)
        covering = next(line for line in baseline.splitlines()
                        if "When a failing check is the covering check" in line)
        self.assertNotIn("Either way", covering, "the report must follow the decision, not be the same for both")
        self.assertLess(covering.index("Without them the warning stays open"),
                        covering.index("`Verification Warning: OPEN`"))
        self.assertEqual(covering.count("ACCEPTED BY OWNER"), 2)   # the ledger record and the accepted report only
        self.assertIn("A covering check that runs and fails closes nothing: the warning stays open.", section)
        self.assertIn("never create it again; verify it, confirm `checkpoint.py diff NN-final` reports no changes",
                      final)
        maintenance = own["references/standard-alignment.md"].split("## Maintaining this bundle")[1]
        self.assertIn("rewrite each link target `](../SKILL.md` to `](../standard.md`", maintenance)
        self.assertNotIn("relative links intact", maintenance)

    def test_a_project_without_an_example_tree_still_has_a_route(self):
        router = self.own_instructions()["references/standard-alignment.md"]
        self.assertFalse((BUNDLE / "references" / "trees" / "game.md").exists())
        for words in ("A project with no matching example tree — a game, for instance — is still judged",
                      "conventions of its engine or framework", 'record "no example tree"',
                      "never force it into another family's tree"):
            with self.subTest(words=words):
                self.assertIn(words, router)


if __name__ == "__main__":
    unittest.main()
