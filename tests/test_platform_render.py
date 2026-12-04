"""A4 renderer boundary: unsupported hosts refuse before plan or browser operations.

Windows/Linux invoke the copied script directly with an unprimed profile. macOS
simulates an unsupported platform after separately measuring a bare interpreter
startup: Apple's CLT Python may create user cache files before script code runs.
That macOS case proves no additional script-side changes, not native unsupported
platform behavior or absence of interpreter-startup writes.
"""
from test_render_map import current_plan
import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "vibe-to-engineering" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import platformgate
import render_pdf


class RendererPlatform(unittest.TestCase):
    def test_only_browser_signals_offer_sandbox_guidance_and_preserve_the_previous_pdf(self):
        hint = ("Chrome may be blocked by a sandbox. If your agent runs commands in a sandbox, "
                "ask to run this PDF step outside it.")
        cases = (
            (subprocess.CompletedProcess([], -6, b"", b"fixture browser log"), "exit -6", True),
            (subprocess.CompletedProcess([], 7, b"", b"fixture browser log"), "exit 7", False),
            (subprocess.TimeoutExpired([], 180), "did not finish within 3 minutes", False),
            (subprocess.CompletedProcess([], -6, b"", b"Content Security Policy"), "content security policy", False),
            (subprocess.CompletedProcess([], 0, b"", b"fixture browser log"), "exit 0", False),
        )
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            project = base / "project"
            project.mkdir()
            html, pdf = project / "plan.html", project / "plan.pdf"
            html.write_bytes(current_plan("<p>Example</p>"))
            pdf.write_bytes(b"previous PDF")
            name_map = base / "private-map.json"
            name_map.write_text('{"fixture browser log":"private-log"}', encoding="utf-8")
            for response, reason, signalled in cases:
                for confidential in (False, True):
                    args = ["render_pdf.py", str(html), str(pdf)]
                    if confidential:
                        args += ["--name-map", str(name_map)]
                    out = io.StringIO()
                    with self.subTest(reason=reason, confidential=confidential), \
                            mock.patch.object(render_pdf, "require_supported_platform"), \
                            mock.patch.object(render_pdf, "find_browser", return_value="/fixture/browser"), \
                            mock.patch.object(render_pdf.subprocess, "run", side_effect=[response]) as launch, \
                            contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                        self.assertEqual(render_pdf.main(args), 1)
                        self.assertEqual(launch.call_count, 1)
                        self.assertNotIn("--no-sandbox", launch.call_args.args[0])
                        self.assertEqual(pdf.read_bytes(), b"previous PDF")
                        output = out.getvalue()
                        if confidential:
                            self.assertIn("Confidential plan printing failed.", output)
                            self.assertNotIn("fixture browser log", output)
                            self.assertNotIn("/fixture/browser", output)
                        else:
                            self.assertIn(reason, output)
                        self.assertEqual(output.count(hint), int(signalled))

    def test_unsupported_platform_refuses_before_argument_paths_or_io(self):
        for platform in ("win32", "linux", "freebsd"):
            for argv in ([], ["render_pdf.py", "private-plan.html", "existing-plan.pdf"]):
                with self.subTest(platform=platform, argv=argv):
                    error = io.StringIO()
                    with mock.patch.object(platformgate.sys, "platform", platform), \
                            mock.patch.object(render_pdf, "Path", side_effect=AssertionError("path access")), \
                            mock.patch.object(render_pdf, "find_browser", side_effect=AssertionError("browser lookup")), \
                            mock.patch.object(render_pdf.tempfile, "mkdtemp", side_effect=AssertionError("scratch creation")), \
                            mock.patch.object(render_pdf.subprocess, "run", side_effect=AssertionError("child launch")), \
                            contextlib.redirect_stderr(error):
                        self.assertEqual(render_pdf.main(argv), 1)
                    self.assertIn("macOS", error.getvalue())

    def test_supported_platform_reaches_existing_markup_refusal(self):
        # This mocks only the platform predicate; it makes no native macOS claim.
        with tempfile.TemporaryDirectory(prefix="v2e-render-markup-") as folder:
            html, pdf = Path(folder) / "plan.html", Path(folder) / "plan.pdf"
            html.write_bytes(current_plan("<p>{{PROJECT}}</p>"))
            error = io.StringIO()
            with mock.patch.object(platformgate.sys, "platform", "darwin"), \
                    mock.patch.object(render_pdf, "find_browser", side_effect=AssertionError("browser lookup")), \
                    contextlib.redirect_stderr(error):
                self.assertEqual(render_pdf.main(["render_pdf.py", str(html), str(pdf)]), 1)
            self.assertIn("unfilled placeholders", error.getvalue())
            self.assertFalse(pdf.exists())

    def test_plain_python_refusal_adds_no_files_after_interpreter_startup(self):
        with tempfile.TemporaryDirectory(prefix="v2e-render-refusal-") as folder:
            base = Path(folder)
            scripts = base / "scripts"
            scripts.mkdir()
            for name in ("render_pdf.py", "platformgate.py", "trusted_tools.py"):
                (scripts / name).write_bytes((SCRIPTS / name).read_bytes())
            html, pdf = base / "plan.html", base / "plan.pdf"
            html.write_bytes(b"<!DOCTYPE html><p>synthetic plan</p>")
            pdf.write_bytes(b"existing PDF must survive")
            (base / "sentinel").write_bytes(b"unrelated file")

            def snapshot():
                return {p.relative_to(base).as_posix():
                        (None if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                        for p in base.rglob("*")}

            # Do not inherit -B's environment equivalent or redirect caches outside
            # the copied script tree: plain invocation must protect itself.
            env = {name: value for name, value in os.environ.items()
                   if name not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX", "PYTHONPATH")}
            env.update(V2E_BROWSER=str(base / "must-not-run"), HOME=str(base), USERPROFILE=str(base),
                       TMPDIR=str(base), TMP=str(base), TEMP=str(base))
            if sys.platform == "darwin":
                unprimed = snapshot()
                startup = subprocess.run([sys.executable, "-c", "pass"], env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
                self.assertEqual(startup.returncode, 0, startup.stderr.decode("utf-8", "replace"))
                primed = snapshot()
                self.assertEqual({name: primed.get(name) for name in unprimed}, unprimed,
                                 "bare interpreter startup changed an existing fixture")
                print("macOS bare interpreter startup created: " +
                      repr(sorted(set(primed) - set(unprimed))))
            before = snapshot()
            command = [sys.executable, str(scripts / "render_pdf.py"), str(html), str(pdf)]
            if sys.platform == "darwin":
                # On macOS simulate an unsupported subprocess. Windows/Linux
                # exercise the native boundary without modifying sys.platform.
                # Import only built-in sys before the script disables bytecode;
                # importing runpy first can populate CLT Python's user cache.
                code = ("import sys; sys.path.insert(0,sys.argv[1]); "
                        "script=sys.argv[2]; sys.argv=sys.argv[2:]; sys.platform='linux'; "
                        "exec(compile(open(script, 'rb').read(), script, 'exec'), "
                        "{'__name__': '__main__', '__file__': script})")
                command = [sys.executable, "-c", code, str(scripts)] + command[1:]
            done = subprocess.run(command, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=15)
            self.assertEqual(done.returncode, 1, done.stderr.decode("utf-8", "replace"))
            self.assertIn(b"macOS", done.stderr)
            self.assertEqual(snapshot(), before, "refusal changed files after interpreter startup")
            self.assertFalse(any(scripts.rglob("__pycache__")), "the skill created a bytecode cache")
            self.assertFalse(any(scripts.rglob("*.pyc")), "the skill created bytecode")


class PreapprovalTools(unittest.TestCase):
    """Inspect proposed launches without executing any fixture executable."""

    def test_git_pins_the_program_and_helper_search_path(self):
        import gitrun
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            inherited = os.pathsep.join((".", str(project), "relative-tools"))
            reply = subprocess.CompletedProcess([], 0, b"", b"")
            with mock.patch.dict(os.environ, {"PATH": inherited, "GIT_EXEC_PATH": str(project)}), \
                    mock.patch.object(gitrun.subprocess, "run", return_value=reply) as launch:
                gitrun.git(["version"], cwd=project)
            program = Path(launch.call_args.args[0][0])
            self.assertTrue(program.is_absolute())
            self.assertTrue(program.is_file())
            child = launch.call_args.kwargs["env"]
            self.assertNotIn("GIT_EXEC_PATH", child)
            self.assertTrue(all(Path(entry).is_absolute() for entry in child["PATH"].split(os.pathsep)))
            self.assertNotIn(str(project), child["PATH"].split(os.pathsep))
            if sys.platform == "darwin":
                # The caller's trusted working directory can be anywhere outside the project.
                (project / "fixture.txt").write_text("sample", encoding="utf-8")
                with tempfile.TemporaryDirectory() as profile:
                    env = {"PATH": "/usr/bin:/bin", "HOME": profile, "TMPDIR": profile}
                    done = subprocess.run([sys.executable, "-IB", str(SCRIPTS / "checkpoint.py"),
                                           "--project", str(project), "tree", "--current"],
                                          cwd="/", capture_output=True, timeout=15, env=env)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(b"fixture.txt", done.stdout)

    def test_git_refuses_an_unavailable_or_project_owned_identity_before_launch(self):
        import gitrun
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            fixture = project / "git"
            fixture.touch()
            fixture.chmod(0o700)
            for identity in (fixture, project / "missing", Path("relative-git")):
                with self.subTest(identity=identity), \
                        mock.patch.object(gitrun, "SYSTEM_GIT", identity, create=True), \
                        mock.patch.object(gitrun.subprocess, "run") as launch:
                    with self.assertRaises(gitrun.Fail):
                        gitrun.git(["version"], cwd=project)
                    launch.assert_not_called()

    def test_plan_renderer_refuses_project_and_relative_browser_choices_before_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            state = project / ".vibe-to-engineering"
            state.mkdir()
            html, pdf = state / "plan.html", state / "plan.pdf"
            html.write_bytes(current_plan("<p>Sample</p>"))
            fixture = project / "browser"
            fixture.touch()
            fixture.chmod(0o700)
            relative = os.path.relpath(str(fixture))
            for choice in (str(fixture), relative):
                with self.subTest(choice=choice), \
                        mock.patch.object(render_pdf, "require_supported_platform"), \
                        mock.patch.dict(os.environ, {"V2E_BROWSER": choice}), \
                        mock.patch.object(render_pdf.subprocess, "run") as launch, \
                        contextlib.redirect_stderr(io.StringIO()):
                    code = render_pdf.main(["render_pdf.py", str(html), str(pdf)])
                    launch.assert_not_called()
                    self.assertEqual(code, 3)
                    self.assertFalse(pdf.exists())
            if os.name == "posix":
                alias = project / "plan-folder"
                alias.symlink_to(state, target_is_directory=True)
                with mock.patch.object(render_pdf, "require_supported_platform"), \
                        mock.patch.dict(os.environ, {"V2E_BROWSER": str(fixture)}), \
                        mock.patch.object(render_pdf.subprocess, "run", side_effect=AssertionError("launch")) as launch, \
                        contextlib.redirect_stderr(io.StringIO()):
                    code = render_pdf.main(["render_pdf.py", str(alias / html.name), str(pdf)])
                    launch.assert_not_called()
                    self.assertEqual(code, 3)
                    self.assertFalse(pdf.exists())


if __name__ == "__main__":
    unittest.main()
