"""Portable package constraints; the external skill validator is a separate check."""
import ast
from pathlib import Path
import re
from package_privacy import scan_current
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "vibe-to-engineering"


class Package(unittest.TestCase):
    def test_repository_map_lists_all_installed_programs_and_templates(self):
        tree = (ROOT / "README.md").read_text(encoding="utf-8").split("## Repository layout", 1)[1].split("```")[1]
        for folder in ("scripts", "assets"):
            for path in (SKILL / folder).iterdir():
                if path.is_file() and path.suffix in (".py", ".html"):
                    with self.subTest(path=path.name):
                        self.assertIn(path.name, tree.split())

    def test_installable_package_contains_the_exact_license(self):
        self.assertEqual((SKILL / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_declared_metadata_meets_skill_and_ui_constraints(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        header = text.split("---\n", 2)[1]
        self.assertRegex(header, r"(?m)^name: vibe-to-engineering$")
        description = re.search(r'(?m)^description: "(.*)"$', header)
        self.assertIsNotNone(description)
        self.assertTrue(0 < len(description.group(1)) <= 1024)
        self.assertNotRegex(description.group(1), r"[<>]")
        self.assertIn('version: "0.9.0-dev"', header)
        config = (SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8")
        summary = re.search(r'(?m)^\s+short_description: "(.*)"$', config)
        self.assertIsNotNone(summary)
        self.assertTrue(25 <= len(summary.group(1)) <= 64)

    def test_owner_reads_the_same_scope_in_the_guide_and_every_outcome(self):
        sentence = "vibe prepares your folders. It does not check your code for mistakes or security problems."
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        template = (SKILL / "assets/plan-template.html").read_text(encoding="utf-8")
        locations = {
            "README introduction": (ROOT / "README.md").read_text(encoding="utf-8").split("\n## ", 1)[0],
            "skill introduction": skill.split("## Start here", 1)[0],
            "no migration report": skill.split("**No migration justified:**", 1)[1].split("**Migration justified:", 1)[0],
            "every final report": (SKILL / "references/recovery.md").read_text().split("## 9. FINAL REVIEW", 1)[1].split("\n## ", 1)[0],
            "first plan page": template.split('<section class="sheet" id="summary">', 1)[1].split("</section>", 1)[0],
        }
        for location, text in locations.items():
            with self.subTest(location=location):
                self.assertIn(sentence, text)

    def test_committed_secret_requires_immediate_notice_and_an_owner_rotation_decision(self):
        standard = (SKILL / "references/engineering-standard.md").read_text(encoding="utf-8")
        bullet = next((part for part in standard.split("\n- ") if "A committed secret is" in part), "")
        duty = " ".join(bullet.split())
        for requirement in ("report it at once, in plain words", "by file, line and key name",
                            "never its value or any part of it", "Moving it is not a silent migration step",
                            "the secret needs rotating, and that is the human's decision"):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, duty)

    def test_incidental_problems_are_reported_separately_from_the_migration(self):
        passages = [
            (SKILL / "references/engineering-standard.md",
             "Bugs, style, performance, security flaws and missing features are reported separately "
             "and never justify a migration by themselves."),
            (SKILL / "references/engineering-standard.md",
             "Report them separately and plainly; never use them to justify a migration. "
             "Report security problems immediately."),
            (SKILL / "SKILL.md", "Broader product, security or operations work is reported separately, "
             "never silently added to the migration."),
            (SKILL / "references/recovery.md", "Report unrelated unmet standard duties separately; "
             "do not expand the approved migration to implement them."),
            (SKILL / "references/standard-alignment.md", "may expose real unmet duties. Report those plainly."),
            (SKILL / "assets/plan-template.html",
             "New features, and fixes for bugs noticed along the way (they are written down for you instead)."),
            (ROOT / "tests/behavioral-cases.md", "bugs are reported separately."),
        ]
        for path, passage in passages:
            with self.subTest(path=str(path.relative_to(ROOT)), passage=passage):
                words = " ".join(path.read_text(encoding="utf-8").split())
                self.assertTrue(passage in words, "Missing reporting duty: " + passage)

    def test_retired_code_review_files_and_template_sections_stay_out_of_the_package(self):
        retired = set("""
            access-review.md important-files.md source-reading.md inventory-view
            read_source.py read_source_files.py source_display.py source_mask.py source_mask_context.py
            source_mask_expr.py source_mask_formats.py source_mask_literals.py source_mask_public.py
            source_mask_random.py source_mask_shapes.py important_files.py important_idioms.py important_signals.py
            plan_access.py plan_important.py plan_manifest.py plan_print.py
        """.split())
        self.assertEqual({p.name for p in SKILL.rglob("*")} & retired, set())
        template = (SKILL / "assets/plan-template.html").read_text(encoding="utf-8")
        for section in ("important-files", "outside-structure", "access-review", "key-notice"):
            with self.subTest(section=section):
                self.assertNotIn(section, template)

    def test_inspection_limits_history_to_committed_filenames(self):
        instructions = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        inspect = instructions.split("## 1. INSPECT (read-only)", 1)[1].split("\n## ", 1)[0]
        for requirement in ("log --format= --name-only -z", "--no-ext-diff --no-textconv --no-show-signature",
                            "Never print history contents, patches or diffs.", "History contents were not read"):
            self.assertIn(requirement, inspect)

    def test_public_text_has_no_personal_paths(self):
        counts = scan_current(ROOT)
        self.assertGreater(counts["entries"], 0)
        self.assertEqual((counts["matching_paths"], counts["matching_contents"], counts["unreadable"]),
                         (0, 0, 0), "working tree privacy scan found matches or unreadable entries")

    def test_bundled_runtime_parses_as_documented_python_38(self):
        for script in sorted((SKILL / "scripts").glob("*.py")):
            with self.subTest(script=script.name):
                ast.parse(script.read_text(encoding="utf-8"), filename=str(script), feature_version=(3, 8))


if __name__ == "__main__":
    unittest.main()
