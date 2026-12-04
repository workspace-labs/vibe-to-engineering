"""Disposable project, approved plans and print fixture for map and plan command tests."""
import contextlib
from html import escape
import importlib.util
import io
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "scripts"
SCRIPT = SCRIPTS / "render_map.py"
APPROVAL = "PLAN APPROVED v1"
ALL_GREEN = "VIBE-TO-ENGINEERING — ALL GREEN"
PDF_FIXTURE = b"%PDF-1.4\nfixture\n"
SCOPE_SENTENCE = "vibe prepares your folders. It does not check your code for mistakes or security problems."


def current_plan(content=""):
    return ('<!DOCTYPE html><html class="v2e-plan-5"><body><section class="sheet" id="summary"><p>'
            + SCOPE_SENTENCE + '</p><p>Plan version 1</p></section>' + content + '</body></html>').encode()


class MapFixture:
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="v2e-map-test-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.project = self.base / "project"
        (self.project / "src").mkdir(parents=True)
        self.state = self.project / ".vibe-to-engineering"
        self.state.mkdir()
        (self.state / ".gitignore").write_bytes(b"*\n")
        self.plan = self.state / "Engineering-Migration-Plan.html"
        self.ledger = self.state / "ledger.md"
        self.mapping = self.state / "migration-map.json"
        self.html = self.state / "Migration-Map.html"
        self.pdf = self.state / "Migration-Map.pdf"
        (self.project / "src" / "large.py").write_bytes(b"# original\n" * 20)
        self.specification = {
            "schema": 1,
            "plan_version": "1",
            "project": "Sample",
            "sources": [{"path": "src/large.py", "lines": 20, "parts": [
                {"id": "flow", "label": "Flow", "from": 1, "to": 12},
                {"id": "record", "label": "Record", "from": 13, "to": 20},
            ]}],
            "phases": [
                {"number": 1, "title": "Move flow", "files": [
                    {"path": "src/flow.py", "lines_low": 10, "lines_high": 15,
                     "from": [{"part": "flow", "exact": True}]},
                ]},
                {"number": 2, "title": "Move records", "files": [
                    {"path": "src/records.py", "lines_low": 5, "lines_high": 9,
                     "from": [{"part": "record", "exact": False}]},
                ]},
            ],
        }
        self.write_plan()
        self.write_ledger(APPROVAL)
        self.write_mapping()

    def write_plan(self, *, version=None, evidence=None, old_lines=None, without_evidence=(), legacy=False,
                   current_form=False):
        version = self.specification["plan_version"] if version is None else version
        evidence = {} if evidence is None else evidence
        old_lines = {} if old_lines is None else old_lines
        files = [file for phase in self.specification["phases"] for file in phase["files"]]
        sources = self.specification["sources"]
        parts = {part["id"]: (source["path"], part["from"], part["to"])
                 for source in sources for part in source["parts"]}
        paths = [source["path"] for source in sources] + ["src/decoy.py.backup"] + [file["path"] for file in files]
        rows = "".join('<tr><td class="path">%s</td></tr>' % escape(path) for path in paths)
        owners = {file["path"]: phase["number"] for phase in self.specification["phases"] for file in phase["files"]}
        new_rows = []
        for file in files:
            path = file["path"]
            if path in without_evidence:
                continue
            ranges = {}
            for link in file["from"]:
                source, start, end = parts[link["part"]]
                prefix = "" if link["exact"] else "part of "
                ranges.setdefault(source, []).append(f"{prefix}{start}–{end}")
            cell = "; ".join(f"{source}: {', '.join(items)}" for source, items in ranges.items()) or "none"
            state = "exact" if all(link["exact"] for link in file["from"]) else "not yet exact: split boundary"
            new_rows.append(
                '<tr><td class="path">%s</td><td>%s</td><td>F1</td>'
                '<td>%sExtract a responsibility</td><td>%s</td></tr>' %
                (escape(path), escape(old_lines.get(path, cell)),
                 "" if legacy else "<b>Phase %d / %d–%d lines</b><br>" % (owners[path], file["lines_low"], file["lines_high"]),
                 escape(evidence.get(path, state))),
            )
        headings = "".join(
            '<article class="phase"><h3><span>Phase %d — %s</span>'
            '<span class="badge low">Low risk</span></h3></article>' % (phase["number"], escape(phase["title"]))
            for phase in self.specification["phases"]
        )
        form_class = ' class="v2e-plan-5"' if current_form else ''
        if current_form:
            measurements = {source["path"]: [source["lines"], hashlib.sha256(
                (self.project / source["path"]).read_bytes()).hexdigest()] for source in sources}
            form_class += ' data-v2e-measurements="%s"' % escape(json.dumps({"files": measurements, "protected": []}))
        scope = '<p>' + SCOPE_SENTENCE + '</p>' if current_form else ''
        self.plan.write_text(
            '<!DOCTYPE html><html' + form_class + '><head><meta charset="utf-8"><title>Sample plan</title></head><body>'
            '<section class="sheet" id="summary">' + scope + '<div class="meta"><span>Plan version ' + escape(version) +
            '</span></div></section><section class="sheet" id="files"><h2>Every file</h2><table><tbody>' + rows +
            '</tbody></table><h3>Why each new file exists</h3><table id="new-files"><tbody>' + "".join(new_rows) +
            '</tbody></table></section><section class="sheet" id="phases">' + headings + '</section></body></html>',
            encoding="utf-8",
        )
        self.fingerprint_plan()

    def fingerprint_plan(self):
        self.specification["plan_fingerprint"] = subprocess.check_output(
            ["git", "hash-object", "--no-filters", str(self.plan)], cwd=self.project, text=True,
        ).strip()

    def write_ledger(self, *events, body="", fingerprints=None):
        if fingerprints is None:
            approval = "PLAN APPROVED v" + self.specification["plan_version"]
            fingerprints = {approval: self.specification["plan_fingerprint"]}
        entries = ["# Ledger\n\n"]
        for index, event in enumerate(events):
            if event in fingerprints:
                entries.append("Plan fingerprint: `%s`\n\n" % fingerprints[event])
            presented = event in fingerprints and b"v2e-plan-5" in self.plan.read_bytes()
            if presented:
                entries.append("Plan presentation: %s %s html-only\n" % ("1" * 32, fingerprints[event]))
            entries.append("## 2026-11-21T10:00:%02dZ — %s — synthetic event\n\n" % (index, event))
            if presented:
                entries[-1] = entries[-1].rstrip("\n") + "\n"
                entries.append("Approved presentation: %s\n" % ("1" * 32))
        self.ledger.write_text("".join(entries) + body, encoding="utf-8")

    def write_mapping(self):
        self.mapping.write_text(json.dumps(self.specification), encoding="utf-8")

    def approved_copy(self, version=None):
        version = self.specification["plan_version"] if version is None else version
        return self.state / ("approved-map-v%s.json" % version)

    def seed_approved_copy(self):
        with self.approved_copy().open("x", encoding="utf-8") as archive:
            json.dump(self.specification, archive)


class MapCommandFixture(MapFixture):
    def setUp(self):
        super().setUp()
        spec = importlib.util.spec_from_file_location("render_map_under_test", str(SCRIPT))
        self.renderer = importlib.util.module_from_spec(spec)
        script_path = mock.patch.object(sys, "path", [str(SCRIPTS)] + sys.path)
        script_path.start()
        self.addCleanup(script_path.stop)
        spec.loader.exec_module(self.renderer)
        profile = mock.patch.dict(os.environ, {"HOME": str(self.home), "USERPROFILE": str(self.home)})
        profile.start()
        self.addCleanup(profile.stop)

    @staticmethod
    def fake_pdf(argv):
        Path(argv[-1]).write_bytes(PDF_FIXTURE)
        return 0

    def run_map(self, renderer=None, **gate):
        output = io.StringIO()
        with mock.patch.object(self.renderer, "require_supported_platform", **gate), \
                mock.patch.object(self.renderer.render_pdf, "print_map", side_effect=renderer or self.fake_pdf) as pdf, \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = self.renderer.main([str(SCRIPT), "--project", str(self.project)])
        return code, output.getvalue(), pdf

    def snapshot_state(self):
        def record(path):
            info = path.lstat()
            body = (path.read_bytes() if stat.S_ISREG(info.st_mode) else
                    os.readlink(path) if stat.S_ISLNK(info.st_mode) and os.name != "nt" else None)
            return info.st_mode, info.st_ino, info.st_mtime_ns, body

        if self.state.is_symlink():
            return {".": record(self.state)}
        return {str(path.relative_to(self.state)): record(path) for path in self.state.rglob("*")}

    def assert_refuses(self, *reason, saves_approval=False):
        before = self.snapshot_state()
        code, output, pdf = self.run_map()
        self.assertNotEqual(code, 0, output)
        self.assertTrue(output.strip())
        self.assertNotIn("Traceback", output)
        if reason:
            self.assertTrue(any(word in output.lower() for word in reason), output)
        pdf.assert_not_called()
        after = self.snapshot_state()
        if saves_approval:
            archive = self.approved_copy()
            self.assertEqual(json.loads(archive.read_bytes()), self.specification)
            del after[archive.name]
        self.assertEqual(after, before)

    def map_text(self):
        code, output, pdf = self.run_map()
        self.assertEqual(code, 0, output)
        pdf.assert_called_once()
        self.assertEqual(self.pdf.read_bytes(), PDF_FIXTURE)
        return self.html.read_text(encoding="utf-8")

    def phase_card(self, text, number):
        card = re.search(r'<article\b[^>]*\bid="phase-%d"[^>]*>(.*?)</article>' % number, text, re.S)
        self.assertIsNotNone(card, "phase %d card is missing" % number)
        return card.group(1)

    def assert_states(self, text, first, second):
        for number, state in enumerate((first, second), 1):
            self.assertRegex(self.phase_card(text, number), r">\s*%s\s*<" % state)

    @contextlib.contextmanager
    def fixture_link(self, path, target, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except OSError as error:
            if os.name != "nt" or getattr(error, "winerror", None) not in (5, 1314):
                raise
            # Windows may deny creation to an unprivileged process. Present the
            # link's lstat at the same boundary without requiring that privilege.
            if directory:
                path.mkdir()
            else:
                path.write_bytes(b"not an actual source file\n")
            real_lstat = os.lstat

            def linked_lstat(candidate, *args, **kwargs):
                result = real_lstat(candidate, *args, **kwargs)
                if Path(candidate) != path:
                    return result
                attributes = {name: getattr(result, name) for name in dir(result) if name.startswith("st_")}
                attributes.update(st_mode=stat.S_IFLNK, st_file_attributes=0x400)
                return SimpleNamespace(**attributes)

            with mock.patch.object(os, "lstat", side_effect=linked_lstat):
                yield
        else:
            yield

    def approve_revision_after_phase_one(self, original_fingerprint, *, version="2"):
        self.specification["plan_version"] = version
        self.write_plan()
        self.write_mapping()
        revised = "PLAN APPROVED v" + version
        self.write_ledger(
            APPROVAL, "PHASE 1 STARTED", "PHASE 1 COMPLETE", revised,
            fingerprints={APPROVAL: original_fingerprint, revised: self.specification["plan_fingerprint"]},
        )
