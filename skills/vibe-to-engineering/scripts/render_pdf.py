#!/usr/bin/python3 -I
"""Render Engineering-Migration-Plan.html to a PDF with a Chrome-family browser.

    /usr/bin/python3 -IB render_pdf.py <plan.html> <plan.pdf>        (macOS only)

Standard library only. It uses a Chrome, Chromium, Edge or Brave browser that is
already installed, or one downloaded by Playwright; set V2E_BROWSER to a browser's
full path to choose one. Execution refuses on unsupported platforms before
reading the plan, locating a browser or writing files. It refuses a plan with unfilled
placeholders, scripts, external resources, nested documents or local files — reading
the markup decoded, as the browser does — and blocks every network lookup while
printing. It prints a temporary copy that starts with a content security policy, so
the browser itself runs no script and loads nothing but images written into the plan,
whatever markup got past the checks — and if the browser reports the policy ignored or
anything running into it, nothing is printed.

Exit codes: 0 written; 1 refused or failed; 2 usage; 3 no browser found.
"""

import sys

# Unsupported execution must not create caches before the platform gate runs.
sys.dont_write_bytecode = True

import glob
import os
import re
import subprocess
import tempfile
from enum import IntEnum
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # support isolated Python (-I)
from trusted_tools import external_executable, inside_project, tool_environment
from platformgate import PlatformRefusal, require_supported_platform

PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}|\{\{")
# A plan is static. (Turning scripts off in the browser also stops it printing, so they are refused here.)
SCRIPT = re.compile(r"""<script\b|<[^>]*\son[a-z]+\s*=""", re.I)

# The markup a plan may use: the template's, plus plain text markup. Anything else — frames, objects, embeds, links
# to other files, a <base>, forms, media, SVG — could run code or bring another document or file into the PDF.
ELEMENTS = {"html", "head", "meta", "title", "style", "body", "section", "article", "header", "footer", "main", "div",
            "span", "p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "dl", "dt", "dd", "table", "caption",
            "colgroup", "col", "thead", "tbody", "tfoot", "tr", "th", "td", "pre", "code", "b", "strong", "i", "em",
            "u", "s", "small", "sub", "sup", "br", "hr", "blockquote", "figure", "figcaption", "abbr", "mark", "kbd",
            "samp", "var", "img"}
ATTRIBUTES = {"class", "id", "style", "lang", "dir", "title", "colspan", "rowspan", "span"}
ELEMENT_ATTRIBUTES = {"html": {"data-v2e-measurements"}, "meta": {"charset", "name", "content"}, "img": {"src", "srcset", "alt", "width", "height"}}
# The same kinds of markup, looked for in the raw text too: odd markup that Python's parser reads differently from
# the browser's (a comment closed with "--!>", for example) cannot hide them.
NESTED = re.compile(r"""<\s*(script|iframe|frame|frameset|object|embed|applet|portal|fencedframe|base|link|svg|math)\b"""
                    r"""|<[^>]*[\s"'/](srcdoc|http-equiv)\s*=""", re.I)
CSS_LOADS = re.compile(r"""(?<![\w-])(?:image-set|-webkit-image-set|image|element|cross-fade|src)\s*\(|@import""", re.I)
CSS_URL = re.compile(r"""(?<![\w-])url\s*\(\s*["']?\s*([^"')\s]*)""", re.I)
# A <meta> can send the page to another address (a refresh), which no content policy stops. Every <meta> starts with
# these five characters in the raw text, so only the template's two lines are allowed, whatever parser reads the rest.
META = re.compile(r"<meta\b", re.I)
META_ALLOWED = re.compile(r"""<meta\s+(?:charset\s*=\s*["']?utf-8["']?|name\s*=\s*["']?viewport["']?\s+"""
                          r"""content\s*=\s*"[^"<>]*")\s*/?>""", re.I)
# Put in front of the plan before it prints, so the browser enforces what the checks look for: no script or event
# handler runs, and nothing loads — no local file, no network address — except images and fonts written into the plan.
POLICY = ('<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
          "style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'\">")
# The plan starts with the template's doctype, and only a byte order mark and ordinary (ASCII) whitespace may come
# before it: the browser skips those, while any other character there is body text and pushes everything after it —
# the policy included — out of the head, where the browser ignores the policy (F08).
DOCTYPE = re.compile(r"﻿?[ \t\n\f\r]*<!doctype[^>]*>", re.I)
# What the browser logs when the policy is ignored or when something in the plan runs into it: either way the plan
# is not the static, self-contained document the policy stands for, and nothing is printed.
POLICY_REPORT = re.compile(r'Content Security Policy', re.I)


class PrintFailure(IntEnum):
    # Retain CLI status 1 while letting confidential callers discard browser diagnostics.
    BROWSER_SIGNAL = 1


SANDBOX_HINT = ("Chrome may be blocked by a sandbox. If your agent runs commands in a sandbox, "
                "ask to run this PDF step outside it.")


def report_sandbox_hint(status):
    if status is PrintFailure.BROWSER_SIGNAL:
        print(SANDBOX_HINT, file=sys.stderr)


def address_kind(address):
    """"inline" for data carried in the plan itself, "network" for an http(s) address (the browser's network block
    stops those), "local" for anything else — a file, a relative path, another scheme."""
    address = address.strip().lower()
    if address.startswith("data:"):
        return "inline"
    return "network" if address.startswith(("http:", "https:")) else "local"


def css_problem(css):
    """What in this CSS could load something while the plan prints, or None."""
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    if "\\" in css:
        return "a CSS escape (\\), which can spell url( or @import in disguise"
    found = CSS_LOADS.search(css)
    if found:
        return "CSS " + found.group(0)
    for match in CSS_URL.finditer(css):
        if address_kind(match.group(1)) != "inline":
            return "CSS url(%s)" % match.group(1)[:60]
    return None


class Markup(HTMLParser):
    """Collects what in a plan could run code, or bring in another document or a file, while it prints. Attribute
    values arrive decoded (&#58; is ':'), as the browser reads them."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems, self.css, self.in_style = [], [], False

    def handle_starttag(self, tag, attrs):
        if tag not in ELEMENTS:
            self.problems.append("<%s>" % tag)
        self.in_style = tag == "style"
        for name, value in attrs:
            value = value or ""
            if name not in ATTRIBUTES and name not in ELEMENT_ATTRIBUTES.get(tag, ()):
                self.problems.append('%s="…" on <%s>' % (name, tag))
            elif name == "style":
                self.css.append(value)
            elif name in ("src", "srcset"):
                addresses = [value] if name == "src" else [part.split()[0] for part in value.split(",") if part.split()]
                for address in addresses:  # a network address in srcset is left to the browser's network block
                    if address_kind(address) == "local" or (name == "src" and address_kind(address) == "network"):
                        self.problems.append('%s="%s"' % (name, address[:60]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.in_style = False

    def handle_endtag(self, tag):
        self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            self.css.append(data)


def static_problems(text):
    """Everything in the plan that could run code, or bring in another document or a file, while it prints."""
    problems = ["<%s>" % match.group(1).lower() if match.group(1) else '%s="…"' % match.group(2).lower()
                for match in NESTED.finditer(text)]
    markup = Markup()
    markup.feed(text)
    markup.close()
    problems += markup.problems + [problem for problem in map(css_problem, markup.css) if problem]
    problems += ["<meta> other than the template's charset and viewport lines"
                 for meta in META.finditer(text) if not META_ALLOWED.match(text, meta.start())]
    return list(dict.fromkeys(problems))


def with_policy(text):
    """The plan with POLICY in front of everything it holds — after a leading doctype, so the page keeps its layout."""
    lead = DOCTYPE.match(text)
    return text[:lead.end()] + POLICY + text[lead.end():] if lead else POLICY + text


def browser_candidates():
    """Where Chrome-family browsers usually live on this operating system."""
    home = Path.home()
    found = []
    if sys.platform == "darwin":
        for root in (Path("/Applications"), home / "Applications"):
            for app in ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser", "Google Chrome for Testing"):
                found.append(root / (app + ".app") / "Contents" / "MacOS" / app)
        playwright = home / "Library" / "Caches" / "ms-playwright"
    elif os.name == "nt":
        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(variable)
            if base:
                found += [Path(base, "Google", "Chrome", "Application", "chrome.exe"),
                          Path(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                          Path(base, "Chromium", "Application", "chrome.exe"),
                          Path(base, "BraveSoftware", "Brave-Browser", "Application", "brave.exe")]
        playwright = Path(os.environ.get("LOCALAPPDATA", str(home))) / "ms-playwright"
    else:
        found.append(Path("/snap/bin/chromium"))
        playwright = home / ".cache" / "ms-playwright"
    for pattern in ("chromium_headless_shell-*/*/chrome-headless-shell", "chromium_headless_shell-*/*/chrome-headless-shell.exe",
                    "chromium-*/chrome-*/chrome", "chromium-*/chrome-*/chrome.exe",
                    "chromium-*/chrome-*/*.app/Contents/MacOS/*"):
        found += sorted(glob.glob(str(playwright / pattern)), reverse=True)
    return [str(path) for path in found if path]


def find_browser(project=None):
    project = Path.cwd() if project is None else project
    chosen = os.environ.get("V2E_BROWSER")
    if chosen:
        return external_executable(chosen, project)
    for candidate in browser_candidates():
        executable = external_executable(candidate, project)
        if executable:
            return executable
    return None


def page_count(pdf):
    """Count page objects in the generated Chrome PDF without launching another tool."""
    count = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", pdf.read_bytes()))
    return count or None


def output_path(requested, html):
    """Keep the destination in a real directory and never replace the source plan."""
    requested = requested.expanduser().absolute()
    for path in (requested, *requested.parents):
        if path.is_symlink():
            # macOS exposes its native temporary roots through these exact aliases.
            # A similarly named user link, or a different target, is still refused.
            native_target = {"/tmp": "/private/tmp", "/var": "/private/var"}.get(str(path))
            if path != requested and sys.platform == "darwin" and native_target \
                    and path.resolve(strict=True) == Path(native_target):
                continue
            raise ValueError("output path must not use symlinks: %s" % path)
    if requested.exists() and not requested.is_file():
        raise ValueError("output must be a regular file: %s" % requested)
    parent = requested.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ValueError("output parent must be a directory: %s" % parent)
    pdf = parent / requested.name
    if pdf == html or (pdf.exists() and pdf.samefile(html)):
        raise ValueError("input plan and output PDF must be different files")
    return pdf


def plan_project(requested_html):
    """Use the state directory's owning project, including when reached through an alias."""
    requested = Path(requested_html).expanduser().absolute()
    actual = requested.resolve()
    owners = {folder.parent.resolve() for path in (requested, actual) for folder in path.parents
              if folder.name.casefold() == ".vibe-to-engineering"}
    if len(owners) > 1:
        raise ValueError("plan path refers to conflicting project state directories")
    if owners:
        project = owners.pop()
        if not inside_project(actual, project):
            raise ValueError("plan path leaves its project state directory")
        return project
    return requested.parent.resolve()  # standalone HTML uses its containing directory


def same_state_file(path, standard):
    """Recognize the standard name, including another spelling of it on a case-folding volume."""
    return path == standard or (path.name.casefold() == standard.name.casefold()
                                and path.exists() and standard.exists() and path.samefile(standard))


def render_plan(argv, names=None, *, project=None, derived=False, receipts=None, name_map=None):
    """Print a public plan or a derived report; only the canonical pair can grant approval."""
    if len(argv) != 3:
        return print_document(argv, names, project=project)
    from project_state import LEDGER, PLAN, STATE_DIR, require_untracked_state
    from plan_sections import PublicFormError, check_plan_form
    from private_names import load_name_map
    from mapledger import (NoMatchingApproval, PLAN_PDF, check_approved_presentation, current_approval,
                           pending_presentation)
    from plan_entries import PlanEntries, plan_fingerprint
    from state_records import check_record, locked_state, publish, snapshot

    html = Path(argv[1]).expanduser().resolve()
    if not html.is_file():
        return print_document(argv, names, project=project)
    if project is not None or derived:
        # Evidence and map callers have already assembled their own static HTML.
        return print_document(argv, names, project=project)
    pdf = output_path(Path(argv[2]), html)
    state_project = plan_project(argv[1])
    canonical = same_state_file(html, state_project / STATE_DIR / PLAN)
    if any(folder.name.casefold() == STATE_DIR for folder in pdf.parents):
        require_untracked_state(plan_project(pdf))
    if not canonical:
        source = html.read_bytes()
        check_plan_form(source.decode("utf-8"), require_current=True)
        names = load_name_map(name_map, state_project) if name_map else names
        return print_document(argv, names, source=source)
    import hashlib
    import uuid
    with locked_state(state_project) as (parent, directory):
        plan_info, source = snapshot(directory, PLAN)
        ledger_info, ledger = snapshot(directory, LEDGER)
        fingerprint = plan_fingerprint(state_project, source)
        paired = same_state_file(pdf, state_project / STATE_DIR / PLAN_PDF)
        if paired:
            require_untracked_state(state_project)
            ignore, contents = snapshot(directory, ".gitignore")
            if contents not in (b"*", b"*\n"):
                raise ValueError("The plan's state folder must exclude itself from Git.")
            # Protect an open approval before invalidating a previous draft receipt.
            if ledger and b"Plan presentation: " in ledger:
                try:
                    check_approved_presentation(state_project, ledger.decode("utf-8"), None, fingerprint,
                                                require_open=True)
                except NoMatchingApproval:
                    pass  # A draft or a new run can still be presented for approval.
                else:
                    raise PublicFormError("This plan is already approved. Print a copy under a different file name.")
                ledger = pending_presentation(ledger)
                publish(state_project, parent, directory, {LEDGER: (ledger_info, ledger)}, ignore)
                ledger_info, ledger = snapshot(directory, LEDGER)
        names = load_name_map(name_map, state_project) if name_map else names
        current = check_plan_form(source.decode("utf-8"))
        if not current:
            versions = PlanEntries(source.decode("utf-8")).versions
            if len(versions) != 1:
                raise ValueError("An older plan needs its recorded approval to be printed.")
            current_approval((ledger or b"").decode("utf-8"), versions.pop(), fingerprint)
        if not current or not paired:
            # An export or historical reprint never supplies a new presentation receipt.
            return print_document(argv, names, source=source)
        before_pdf, _ = snapshot(directory, PLAN_PDF)
        with tempfile.TemporaryDirectory(prefix="v2e-presentation-") as scratch:
            candidate = Path(scratch) / PLAN_PDF
            code = print_document([argv[0], argv[1], str(candidate)], names, source=source,
                                  project=state_project, quiet=True)
            if code not in (0, 3):
                return code
            proposals = {}
            identity = "html-only"
            if code == 0:
                pdf_bytes = candidate.read_bytes()
                identity = hashlib.sha256(pdf_bytes).hexdigest()
                proposals[PLAN_PDF] = (before_pdf, pdf_bytes)
                pages = page_count(candidate)
            check_record(directory, PLAN, plan_info)
            require_untracked_state(state_project)
            receipt = uuid.uuid4().hex
            record = f"Plan fingerprint: {fingerprint}\nPlan presentation: {receipt} {fingerprint} {identity}\n"
            proposals[LEDGER] = (ledger_info, (ledger or b"") + b"\n" + record.encode("ascii"))
            publish(state_project, parent, directory, proposals, ignore)
        if code == 0:
            print("wrote %s (%s pages)" % (pdf, pages or "?"))
        if receipts is not None:
            receipts.append(receipt)
        return code


def print_map(argv):
    return main(argv, derived=True)


def print_document(argv, names=None, *, project=None, source=None, quiet=False):
    if len(argv) != 3:
        print("usage: render_pdf.py <plan.html> <plan.pdf>", file=sys.stderr)
        return 2
    requested_html = Path(argv[1]).expanduser().absolute()
    html = requested_html.resolve()
    if not html.is_file():
        print("render_pdf.py: error: plan not found: %s" % html, file=sys.stderr)
        return 2
    from plan_sections import check_plan_form
    text = (html.read_bytes() if source is None else source).decode("utf-8")
    check_plan_form(text)
    if names:
        names.check_html(text)
    left = sorted(set(PLACEHOLDER.findall(text)))
    if left:
        print("render_pdf.py: error: the plan still has unfilled placeholders: %s. Fill them, or write text "
              "that really contains two braces as &#123;&#123;." % ", ".join(left[:10]), file=sys.stderr)
        return 1
    if not DOCTYPE.match(text):
        first = re.search(r"(?i)<!doctype", text)
        print("render_pdf.py: error: the plan must begin with <!DOCTYPE html>, the template's first line, with nothing "
              "but ordinary spaces before it — %s. Remove what comes before it." % (
                  "%d character(s) come before the doctype" % first.start() if first else "it has no doctype"),
              file=sys.stderr)
        return 1
    if SCRIPT.search(text):
        print("render_pdf.py: error: the plan contains a script or an event handler; a plan is static — "
              "remove them.", file=sys.stderr)
        return 1
    # Inspect actual tags and CSS so escaped examples can appear as evidence.
    # static_problems also checks raw malformed markup, and POLICY guards printing.
    problems = static_problems(text)
    if problems:
        print("render_pdf.py: error: the plan holds something that could run code, or bring in another document or a "
              "file, while it prints: %s. A plan is static and self-contained — remove it; text that shows code is "
              "written with &lt; and &gt;." % ", ".join(problems[:10]), file=sys.stderr)
        return 1
    requested_pdf = Path(argv[2])
    pdf = output_path(requested_pdf, html)
    from project_state import STATE_DIR, require_untracked_state
    state_owner = next((part.parent for part in pdf.parents if part.name.casefold() == STATE_DIR), None)
    if state_owner is not None:
        require_untracked_state(state_owner)
    # A guarded publisher can print pinned bytes from external scratch while
    # retaining the inspected project's executable and environment restrictions.
    project = plan_project(requested_html) if project is None else project
    browser = find_browser(project)
    if browser is None:
        where = "V2E_BROWSER=%s must select an absolute executable outside the inspected project" % os.environ["V2E_BROWSER"] if os.environ.get("V2E_BROWSER") \
            else "no Chrome, Chromium, Edge or Brave browser was found"
        print("render_pdf.py: error: %s. The plan is still readable in any browser: %s. To make the PDF, install "
              "one of those browsers or set V2E_BROWSER to one's full path." % (where, html), file=sys.stderr)
        return 3
    # A fresh candidate prevents an old PDF passing as new, without removing the old
    # file. Keeping it beside the destination makes the final replacement atomic.
    with tempfile.TemporaryDirectory(prefix=".v2e-pdf-", dir=str(pdf.parent)) as output_work, \
            tempfile.TemporaryDirectory(prefix="v2e-browser-") as browser_work:
        work = Path(browser_work)
        rendered = Path(output_work) / "plan.pdf"
        page = work / "plan.html"
        page.write_bytes(with_policy(text).encode("utf-8"))
        command = [browser]
        if sys.platform == "darwin":
            # This disposable profile needs no credentials or macOS Keychain prompts.
            command.append("--use-mock-keychain")
        command += ["--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                   "--enable-logging=stderr",  # policy violations must reach the refusal check below
                   "--disable-extensions", "--user-data-dir=" + str(work / "profile"), "--no-pdf-header-footer",
                   "--print-to-pdf-no-header",
                   "--host-resolver-rules=MAP * ~NOTFOUND",  # no host name resolves: nothing is fetched
                   "--print-to-pdf=" + str(rendered), page.as_uri()]
        try:
            done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180,
                                  cwd=str(work), env=tool_environment(project))
        except subprocess.TimeoutExpired:
            print("render_pdf.py: error: %s did not finish within 3 minutes" % browser, file=sys.stderr)
            return 1
        reports = [line for line in done.stderr.decode("utf-8", "replace").splitlines() if POLICY_REPORT.search(line)]
        if reports:
            quoted = re.search(r'"(.*?)"(?:, source:|$)', reports[0])
            print("render_pdf.py: error: the browser reported the plan against its content security policy, so the "
                  "plan is not static and self-contained — nothing was printed. The browser said: %s"
                  % (quoted.group(1) if quoted else reports[0])[:400], file=sys.stderr)
            return 1
        if done.returncode != 0 or not rendered.is_file() or not rendered.read_bytes().startswith(b"%PDF-"):
            detail = done.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
            print("render_pdf.py: error: %s did not produce a successful PDF (exit %s). %s"
                  % (browser, done.returncode, " ".join(detail)), file=sys.stderr)
            if done.returncode < 0:
                report_sandbox_hint(PrintFailure.BROWSER_SIGNAL)
                return PrintFailure.BROWSER_SIGNAL
            return 1
        pages = page_count(rendered)
        size = rendered.stat().st_size // 1024
        output_path(requested_pdf, html)  # refuse a destination changed while the browser ran
        if state_owner is not None:
            require_untracked_state(state_owner)
        os.replace(rendered, pdf)
    if not quiet:
        print("wrote %s (%s pages, %d KB) with %s" % (pdf, pages if pages else "?", size, browser))
    return 0


def main(argv, *, derived=False):
    try:
        require_supported_platform()
    except PlatformRefusal as error:
        print("render_pdf.py: error: %s" % error, file=sys.stderr)
        return 1
    from project_state import TrackedState
    from plan_sections import PublicFormError
    from gitrun import Fail
    try:
        receipts = []
        if "--name-map" in argv:
            import contextlib
            import io

            if len(argv) != 5 or argv[3] != "--name-map":
                raise ValueError("usage: render_pdf.py <plan.html> <plan.pdf> --name-map <absolute-file>")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = render_plan(argv[:3], receipts=receipts, name_map=argv[4])
            print("Confidential plan written." if code == 0 else "Confidential plan printing failed.")
            report_sandbox_hint(code)
        else:
            code = render_plan(argv, derived=derived, receipts=receipts)
        if receipts:
            print("Presentation receipt: " + receipts[0])
        return code
    except (Fail, OSError, UnicodeError, RuntimeError, ValueError) as error:
        if "--name-map" in argv and not isinstance(error, (TrackedState, PublicFormError)):
            error = "confidential plan refused; check the name map and plan text"
        print("render_pdf.py: error: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
