#!/usr/bin/python3 -I
"""List inspection leads from the saved names and the masked reader's text."""
import sys

sys.dont_write_bytecode = True

import json
from pathlib import Path
import re

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_changes import PlanError


# Keep reasons independent of source snippets. The first matching line is an inspection lead.
# Earlier areas sort first, with executable project code ahead of samples and generated copies.
def rule(title, reason, names, code):
    return title, reason, re.compile(names, re.I), re.compile(code, re.I)


RULES = (
    rule("Keys and settings", "key or configuration reference",
         r"(?:^|[/._-])(?:config|settings|credentials?|secrets?|env)(?:[/._-]|$)",
         r"<hidden value>|\b(?:process\.env|import\.meta\.env|os\.environ|BuildConfig)\b|"
         r"\b(?:getenv|env)\s*\(|\b(?:api[_-]?key|client[_-]?secret|access[_-]?token)\b"),
    rule("Identity and permissions", "identity, role or session handling",
         r"(?:^|[/._-])(?:auth(?:entication|orization)?|login|logout|session[s]?|"
         r"identity|rbac|roles?|permissions?|admin(?:istration)?)(?:[/._-]|$)",
         r"\b(?:signIn|signOut|isAdmin|requireRole|getSession|current_user|currentUser|"
         r"authenticate|authorize|hasPermission|isAuthenticated|auth\.uid|session\.(?:get|user)|"
         r"request\.user|req\.user|user\.role|claims\.role|PreAuthorize|authorizeRequests)\b"),
    rule("Database and storage", "stored records, rules or file transfers",
         r"(?:\.sql$|(?:^|[/._-])(?:migrations?|schema|policies|storage|uploads?|downloads?)(?:[/._-]|$))",
         r"\b(?:(?:create|alter|drop)\s+(?:(?:or\s+replace|materialized)\s+)?"
         r"(?:policy|table|function|procedure|trigger|view)|row\s+level\s+security|security\s+definer|"
         r"match\s+/databases|allow\s+(?:read|write)|storage\.from|putObject|getObject|"
         r"uploadFile|downloadFile|send_file|request\.files|req\.file|multipart/form-data)\b"),
    rule("Server entry points", "incoming request handler",
         r"(?:^|[/._-])(?:api|handlers?|endpoints?|controllers?|routes?|server)(?:[/._-]|$)",
         r"(?:\b(?:app|router|server|fastify)\.(?:get|post|put|patch|delete|use|route|listen)\s*\(|"
         r"\b(?:HandleFunc|createServer|urlpatterns|do_GET|do_POST|HttpGet|HttpPost)\b|"
         r"@(?:RestController|RequestMapping|GetMapping|PostMapping|Controller|Route)\b|"
         r"\bexport\s+(?:async\s+)?function\s+(?:GET|POST|PUT|DELETE|PATCH)\s*\()"),
    rule("Outside text, links and commands", "renders outside text, opens a resource or runs a command",
         r"(?:^|[/._-])(?:shell|launcher|webview|subprocess)(?:[/._-]|$)",
         r"\b(?:innerHTML|outerHTML|dangerouslySetInnerHTML|v-html|insertAdjacentHTML|"
         r"openExternal|openURL|window\.open|openFile|readFileSync|readFile|eval|execFile|execSync|"
         r"child_process|subprocess\.(?:run|Popen)|os\.system|Runtime\.getRuntime|ProcessBuilder)\b|"
         r"\b(?:open|fopen|exec|spawn)\s*\("),
    rule("App and browser settings", "desktop, browser or mobile permissions and isolation",
         r"(?:^|/)(?:AndroidManifest\.xml|Info\.plist|[^/]+\.entitlements|manifest\.json|"
         r"electron-builder\.[^/]+|tauri\.conf\.json)$",
         r"\b(?:contextIsolation|nodeIntegration|BrowserWindow|webSecurity|uses-permission|"
         r"android:exported|NSAppTransportSecurity|setJavaScriptEnabled|content.security.policy|"
         r"host_permissions|chrome\.permissions|WKWebView)\b"),
    rule("Other services", "outgoing service request",
         r"(?:^|[/._-])(?:integrations?|webhooks?|httpclient)(?:[/._-]|$)",
         r"\b(?:fetch|XMLHttpRequest|WebSocket|URLSession|HttpClient|HttpRequest|"
         r"urlopen|curl_exec|axios\.(?:get|post|request)|requests\.(?:get|post|request)|"
         r"http\.(?:Get|Post|NewRequest))\s*[.(]"),
    rule("Money, dates and limits", "calculation, deadline or limit",
         r"(?:^|[/._-])(?:billing|payments?|prices?|pricing|tax|quotas?|limits?|deadlines?)(?:[/._-]|$)",
         r"\b(?:amount|price|fee|tax|balance|discount|totalCents|expiry|deadline|expiresAt|"
         r"quota|limit|MAX_[A-Z_]+)\s*(?:[<>!=+*/-]=?|:)|"
         r"\b(?:Date\.now|DateTime\.now|datetime\.(?:now|utcnow)|BigDecimal|Decimal|"
         r"calculate(?:Fee|Total|Price)|rateLimit)\s*\("),
    rule("Saved data, errors and background work", "cached data, quiet error handling or background work",
         r"(?:^|[/._-])(?:workers?|queues?|cron|cache|jobs?|persistence)(?:[/._-]|$)",
         r"\b(?:localStorage|sessionStorage|indexedDB|SharedPreferences|UserDefaults|AsyncStorage|"
         r"enqueue|scheduleJob|WorkManager|setInterval|create_task|serviceWorker|Scheduled)\b|"
         r"\bcatch\s*(?:\([^)]{0,120}\))?\s*\{\s*\}|\bexcept\b[^:\n]{0,100}:\s*pass\b"),
)
LOWER = re.compile(r"(?:^|[/._-])(?:__tests__|tests?|specs?|fixtures?|examples?|samples?|"
                   r"vendor(?:ed)?|generated|dist|min|node_modules)(?:[/._-]|$)", re.I)
MULTILINE_QUIET = re.compile(r"(?:\bexcept\b[^:\n]{0,100}:\s*$|\bcatch\s*(?:\([^)]{0,120}\))?\s*\{\s*$)")
BREAKS = re.compile(r"\r\n?|\n")


def physical_count(text):
    return text.count("\n") + text.count("\r") - text.count("\r\n") + int(bool(text) and not text.endswith(("\r", "\n")))


def classify(raw_path, label, masked, refused):
    """Return only the public path, fixed vocabulary and physical line numbers."""
    path = raw_path.decode("utf-8", "surrogateescape")
    path_words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", path)
    matches = {}
    named = set()
    for index, (_, _, by_name, _) in enumerate(RULES):
        if by_name.search(path) or by_name.search(path_words):
            named.add(index)

    count = None
    if masked is not None:
        lines = BREAKS.split(masked)
        if not lines[-1]:
            lines.pop()
        count = len(lines)
        for number, line in enumerate(lines, 1):
            for index, (_, _, _, signal) in enumerate(RULES):
                if index not in matches and signal.search(line):
                    matches[index] = number
            if number > 1 and line.strip() in ("pass", "}", "};") and MULTILINE_QUIET.search(lines[number - 2]):
                matches.setdefault(len(RULES) - 1, number - 1)

    indexes = sorted(named.union(matches))
    if not indexes and not refused:
        return None
    reasons = [RULES[i][1] + (" (line %d)" % matches[i] if i in matches else " (file name)")
               for i in indexes]
    areas = [RULES[i][0] for i in indexes]
    if refused:
        reasons.append("Contents unavailable: " + refused)
        if not areas:
            areas.append("Unread saved file")
    lower = bool(LOWER.search(path))
    if lower:
        reasons.append("Lower priority (test, sample, generated or vendor path)")
    row = dict(path=label, area="; ".join(areas), reason="; ".join(reasons), lines=count, lower=lower)
    return (lower, indexes[0] if indexes else len(RULES), -len(indexes), label), row


def important_rows(source, added=()):
    result = []
    requested = set(added)
    if len(requested) != len(added):
        raise PlanError("an added file is repeated")
    extra = []
    for path in source.paths:
        masked, reason = source.read(path)
        label = source.label(path)
        item = classify(path, label, masked, reason)
        if label in requested:
            if item:
                raise PlanError("an added file is already in the program list")
            requested.remove(label)
            extra.append(dict(path=label, area="Added", reason="Added by the agent",
                              lines=physical_count(masked), lower=False))
        if item:
            result.append(item)
    source.verify()
    if requested:
        raise PlanError("an added file is outside the saved inventory")
    return [row for _, row in sorted(result, key=lambda pair: pair[0])] + sorted(extra, key=lambda r: r["path"])


def collect_project(project, names=None, added=(), extra=()):
    from read_source_files import open_sources
    return important_rows(open_sources(project, names, extra=extra), added)


def main():
    from platformgate import require_supported_platform, PlatformRefusal
    from read_source import Parser
    from read_source_files import SourceError, protected_paths
    parser = Parser(description=__doc__)
    parser.add_argument("--project", default=".")
    parser.add_argument("--name-map")
    parser.add_argument("--protect", action="append", default=[], metavar="PUBLIC_PATH")
    try:
        args = parser.parse_args()
        require_supported_platform()
        from checkpoint import resolve_project
        from private_names import load_name_map
        project = resolve_project(args.project)
        names = load_name_map(args.name_map, project)
        rows = collect_project(project, names, extra=protected_paths(project, names, args.protect))
        if names:
            names.check_values(rows)
        print(json.dumps(dict(listed=len(rows), lower_priority=sum(r["lower"] for r in rows),
                              files=rows), ensure_ascii=True, indent=2))
        return 0
    except PlatformRefusal as error:
        print(str(error), file=sys.stderr)
    except (PlanError, SourceError) as error:
        from source_mask import mask_source
        try:
            message = mask_source(str(error))
        except ValueError:
            message = "Cannot inventory the project with these public labels."
        print(message, file=sys.stderr)
    except Exception:
        print("Important-file inventory refused. Check the project and its public labels.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
