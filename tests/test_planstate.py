"""Use the public planning command on a disposable project and inspect the published bytes."""
from map_fixture import current_plan
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "scripts"


@unittest.skipUnless(sys.platform == "darwin", "native plan publication requires macOS")
class PlanPublication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        self.state = self.project / ".vibe-to-engineering"

    def call(self, operation, data=b"", ok=True, *args):
        result = subprocess.run([sys.executable, "-IB", str(SCRIPTS / "planstate.py"),
                                 "--project", str(self.project), operation, *args], input=data,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stderr

    def test_current_explicit_fixture_approval_is_required_even_without_a_map(self):
        plan = current_plan()
        self.call("plan", plan)
        html = self.state / "Engineering-Migration-Plan.html"
        rendered = subprocess.run([sys.executable, "-IB", str(SCRIPTS / "render_pdf.py"),
                                   str(html), str(html.with_suffix(".pdf"))], capture_output=True,
                                  env=dict(os.environ, V2E_BROWSER=str(self.root / "absent-browser")))
        self.assertEqual(rendered.returncode, 3, rendered.stderr)
        receipt = rendered.stdout.decode().split("Presentation receipt: ")[1].strip()
        approval = "\n## date — PLAN APPROVED v1 — PLAN ONLY\n".encode()
        ledger = self.state / "ledger.md"
        before = ledger.read_bytes()
        message = self.call("append-ledger", approval, False)
        self.assertIn(b"receipt printed with the plan", message)
        self.assertIn(b"--presentation", message)
        self.assertEqual(ledger.read_bytes(), before)
        self.assertIn(b"presentation changed", self.call(
            "append-ledger", approval, False, "--presentation", "not-the-receipt"))
        self.assertEqual(ledger.read_bytes(), before)
        self.call("append-ledger", approval, True, "--presentation", receipt)
        self.assertIn(b"PLAN ONLY", self.call("check-approval", ok=False))
        self.call("append-ledger", "## date — DISPOSABLE FIXTURE CONFIRMED — ready\n"
                  "Owner: this is disposable and all secrets are synthetic.\n".encode())
        self.call("check-approval")
        self.call("plan", plan + b" ")
        self.assertIn(b"fingerprint", self.call("check-approval", ok=False))
        self.call("plan", plan)
        self.call("append-ledger", "## date — MIGRATION STOPPED — stopped\n".encode())
        self.assertIn(b"ended", self.call("check-approval", ok=False))
        self.assertEqual(sorted(p.name for p in self.state.iterdir()),
                         [".gitignore", "Engineering-Migration-Plan.html", "ledger.md"])

    def test_normal_publication_appends_and_refuses_ambiguous_existing_records(self):
        self.call("plan", current_plan("v1"))
        self.call("plan", current_plan("v2"))
        self.call("append-ledger", b"first")
        self.call("append-ledger", b"second\n")
        self.assertEqual((self.state / "ledger.md").read_bytes(), b"first\nsecond\n")
        self.assertEqual((self.state / ".gitignore").read_bytes(), b"*\n")
        import fcntl
        directory = os.open(self.state, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(directory, fcntl.LOCK_EX)
            self.assertIn(b"busy", self.call("append-ledger", b"concurrent", ok=False))
        finally:
            os.close(directory)
        self.assertEqual((self.state / "ledger.md").read_bytes(), b"first\nsecond\n")
        for name, operation in (("Engineering-Migration-Plan.html", "plan"),
                                ("ledger.md", "append-ledger"), (".gitignore", "plan")):
            with self.subTest(name=name):
                source = self.state / name
                alias = self.root / name
                os.link(source, alias)
                before = source.read_bytes()
                self.assertIn(b"single", self.call(operation, current_plan("third"), ok=False))
                self.assertEqual(source.read_bytes(), before)
                self.assertEqual(alias.read_bytes(), before)
                alias.unlink()

    def test_state_replacement_at_publication_preserves_both_directories(self):
        self.call("plan", current_plan("original"))
        sys.path.insert(0, str(SCRIPTS))
        try:
            import planstate
            import state_records
        finally:
            sys.path.pop(0)
        previous = self.root / "previous"
        successor = self.root / "successor"
        successor.mkdir()
        (successor / planstate.PLAN).write_bytes(b"successor")
        real = state_records.exchange
        def change_after_exchange(*args):
            real(*args)
            if not previous.exists():
                self.state.rename(previous)
                successor.rename(self.state)
        with mock.patch.object(state_records, "exchange", side_effect=change_after_exchange):
            with self.assertRaisesRegex(planstate.Fail, "state directory changed"):
                planstate.run(self.project, "plan", current_plan("proposed"))
        self.assertEqual((self.state / planstate.PLAN).read_bytes(), b"successor")
        self.assertEqual((previous / planstate.PLAN).read_bytes(), current_plan("original"))
        self.assertEqual(sorted(p.name for p in previous.iterdir()), [".gitignore", planstate.PLAN])
