"""Recognize inspection leads that may span a short run of physical source lines."""
from bisect import bisect_right
import re

MAX_LINES = 6


def forms(*patterns):
    # A tilde permits layout whitespace. All gaps and argument fragments are bounded.
    return re.compile("|".join(patterns).replace("~", r"\s{0,100}"), re.I)


METHOD = r"(?:get|post|put|patch|delete|head|options)"
MODEL = r"\b[a-z_]\w{0,79}"
ARGS = r"[^();]{0,180}(?:\([^();]{0,80}\)[^();]{0,100}){0,2}"
ROLE = r"(?:role|roles|permission|permissions)"
LIMIT = r"(?:[mM]ax(?:imum)?(?:_[a-z]\w{0,60}|[A-Z]\w{0,60})|(?:[a-z]\w{0,60})?Limit|[Ll]imit(?:_[a-z]|[A-Z])\w{0,60}|(?:MAX|LIMIT)_[A-Z_]{1,60})"
ERROR = r"(?:[a-z_]\w{0,40}~\.~)?(?:error|err|problem|failure|hasError|isFailure)"
FALLBACK = (r"(?:null\b|undefined\b|None\b|nil\b|false\b|0\b|default(?:_[a-z]\w{0,60}|[A-Z]\w{0,60})?\b|"
            r"\[~\]|\{~\}|(?:list|dict|set|Array\.Empty(?:<[^>]{1,60}>)?)~\(~\)|"
            r"[\"']{2}|[a-z_]\w{0,60}~\{~\}|empty(?:List|Array|Set|Map)~\(~\))")

# A strength applies to the specific form, so a read-only database query remains ordinary.
STRONG = {
    "Identity and permissions": forms(
        r"\bauth~(?:\.|::)~(?:getUser|check|user)~\(", r"\bgetServerSession~\(",
        r"\bDepends~\(~(?:\w{1,64}\.)?get_current_user\b", r"\bevaluatePolicy~\(",
        r"\bability~\.~can~\(", r"\b(?:can\?|authorize!)(?=\s|\()",
        r"\bGate~::~allows~\(", r"(?:\?\.|\.|->)~" + ROLE + r"\b",
        r"\b\w{1,80}~(?:\[~|\.~get~\(~)[\"']" + ROLE + r"[\"']",
        r"\b\w{1,80}~\[~:" + ROLE + r"~\]", r"\b" + ROLE + r"~(?:===?|!==?|<>|\bin\b|\bis\b|\.~(?:includes|contains|has)~\()",
        r"(?:===?|!==?|<>)~[$]?" + ROLE + r"\b",
        r"\b(?:const|let|var)~\{~(?:[\w$]{1,64}~(?::~[\w$]{1,64}~)?,~){0,8}"
        + ROLE + r"~(?=[:,}])[^{};]{0,160}\}~=",
        r"\b(?:if|unless|while)~(?:\(~)?(?:!~|not\s{1,80})?[$]?" + ROLE + r"\b(?=~(?:[):{]|&&|\|\||and\b|or\b|$|\n))",
        r"\bin\s{1,80}[$]?" + ROLE + r"\b(?=~(?:[):{]|&&|\|\||and\b|or\b|$|\n))",
        r"\b(?:return|yield)\s{1,80}[$]?" + ROLE + r"\b(?=[ \t]*(?:$|[\n;),}]))",
        r"(?<![=!<>])=(?!=)~[$]?" + ROLE + r"\b(?=[ \t]*(?:$|[\n;),}]))"),
    "Database and storage": forms(
        r"\bfind(?:One|ById)And(?:Update|Delete|Remove|Replace)~\(",
        MODEL + r"~(?:\.|::)~(?:find|where)~\(" + ARGS + r"\)~(?:\.|->)~(?:update|delete|destroy)~\("),
    "Server entry points": forms(
        r"\bexport\s{1,80}default\s{1,80}(?:async\s{1,80})?function\s{1,80}handler~\(",
        r"\bexport\s{1,80}default\s{1,80}(?:async\s{1,80})?function~(?:\w{1,80}~)?"
        r"\(~(?:req(?:uest)?|_?req)~(?::~[\w.]{1,80}~)?[,]~(?:res(?:ponse)?|_?res)\b",
        r"\bexport\s{1,80}(?:const|let)\s{1,80}" + METHOD + r"~=~(?:async\s{0,80})?(?:\(|\w{1,64}~=>)",
        r"\bDeno~\.~serve~\(",
        r"\bresources\s{0,80}(?:\(~)?:[a-z_]\w*"),
    "Outside text, links and commands": forms(
        r"\bwindow~\.~location~=(?!=)", r"\b(?:HttpResponseRedirect|mark_safe)~\(",
        r"\b(?:addEventListener|on)~\(~[\"']message[\"']~,",
        r"<%[=-]?~raw(?=\s|\()", r"\becho\s{1,80}[$]_GET~\[", r"\bBinaryFormatter\b"),
    "App and browser settings": forms(
        r"[\w.]~\[~[\"'](?:CORS_ALLOW_ALL_ORIGINS|NODE_TLS_REJECT_UNAUTHORIZED)[\"']~\]",
        r"\b(?:CORS_ALLOW_ALL_ORIGINS|NODE_TLS_REJECT_UNAUTHORIZED)\b",
        r"@(?:CrossOrigin|csrf_exempt)\b", r"\b_create_unverified_context~\(",
        r"\bcsrf~\(~\)~\.~disable~\("),
}

ORDINARY = {
    "Keys and settings": forms(r"\bstd~::~env~::~var~\(", r"\$_ENV~\["),
    "Database and storage": forms(MODEL + r"~\.~query~\(" + ARGS + r"\)~\.~filter(?:_by)?~\(",
                                  MODEL + r"~::~where~\(" + ARGS + r"\)~->~(?:first|get|count)~\("),
    "Other services": forms(
        r"\baxios~\(~\{", r"\b_?(?:\w{0,60}Client|http\w{0,60}|client)~\.~(?:Get(?:String|ByteArray|Stream|FromJson)?|"
        r"Send|Post(?:AsJson)?|Put(?:AsJson)?|Patch(?:AsJson)?|Delete)Async(?:~<[^>]{1,80}>)?~\(",
        r"\bFaraday~\.~" + METHOD + r"~\(", r"\$\w{1,80}~->~request~\("),
    "Money, dates and limits": forms(
        r"\b(?:add|differenceIn)(?:Days|Hours|Minutes|Seconds|Weeks|Months|Years)~\(",
        r"\bChronoUnit~\.~(?:DAYS|HOURS|MINUTES|SECONDS|WEEKS|MONTHS|YEARS)~\.~between~\(",
        r"\.~Add~\(~[\w.]{1,80}~\*~time~\.~(?:Hour|Minute|Second|Millisecond|Microsecond|Nanosecond)\b",
        r"\b\d{1,12}~\.~(?:days?|hours?|minutes?|seconds?|weeks?|months?|years?)~\.~(?:from_now|ago)\b",
        r"\.~getTime~\(~\)~[+*/-]", r"[+*/-]~[\w.]{1,80}~\.~getTime~\(",
        r"\.~setDate~\(~[\w.]{1,80}~\.~getDate~\(~\)~[+-]",
        r"\b(?-i:" + LIMIT + r")~[<>]=?", r"[<>]=?~(?:[\w.]{1,80}\.)?(?-i:" + LIMIT + r")\b"),
    "Saved data, errors and background work": forms(
        r"\bcatch~(?:\([^)]{0,100}\)~)?\{~(?:return\b~" + FALLBACK + r"|\})",
        r"\.~catch~\(~(?:\([^)]{0,100}\)|\w{1,80})~=>~(?:\{~return\b~|\(~)?" + FALLBACK,
        r"\bexcept\b[^:\n]{0,120}:~(?:return\b~" + FALLBACK + r"|pass\b)",
        r"\bif\s{1,80}\w{1,80}~!=~nil~\{~return\b~" + FALLBACK,
        r"\bif~(?:\(~)?" + ERROR + r"~(?:!=~(?:nil|null)|is\s{1,80}not\s{1,80}None)?~"
        r"(?:\)~)?(?:[{: ]~)?return\b~" + FALLBACK,
        r"\breturn\b~" + FALLBACK + r"~if\s{1,80}" + ERROR + r"\b",
        r"\bguard\s{1,80}" + ERROR + r"~==~nil\s{1,80}else~\{~return\b~" + FALLBACK,
        r"\brescue\s{1,80}" + FALLBACK, r"\brescue\b[^;\n]{0,100}(?:;|\n)~(?:return\b~)?" + FALLBACK,
        r"\.~getOrNull~\(", r"\btry\?\s{0,80}[a-z_(]",
        r"\bswr~\.~mutate~\(",
        r"\b(?:use(?:Suspense|Infinite|Lazy)?Query|useQueryClient|useMutation|useSWR(?:Infinite)?|setQueryData|setQueriesData|"
        r"invalidateQueries|writeQuery|writeFragment|setTimeout)~\(",
        r"@(?:functools\.)?(?:lru_cache|Cacheable)\b", r"\bCache~::~remember~\("),
}


GO_HANDLERS = {"Server entry points": forms(r"\b\w{1,80}~\.~(?-i:Handle|GET|POST|PATCH|PUT|DELETE|OPTIONS|HEAD)~\(")}

DELIMITERS = ('"', "'", "`", '"' * 3, "'" * 3)
START = re.compile(r"""//|/\*|\#|"{3}|'{3}|["'`]""")
# Escaped delimiters never end a literal. A one-character quote ends at a physical
# newline, except for backticks. Triple quotes and block comments may span lines.
ENDS = {quote: re.compile(r"\\[\s\S]|" + re.escape(quote) +
                          (r"|\n" if quote in ("'", '"') else "")) for quote in DELIMITERS}


def non_code_ranges(source):
    offset = 0
    while True:
        opener = START.search(source, offset)
        if not opener:
            return
        delimiter = opener.group()
        if delimiter in ("#", "//"):
            at = source.find("\n", opener.end())
            offset = len(source) if at < 0 else at
        elif delimiter == "/*":
            at = source.find("*/", opener.end())
            offset = len(source) if at < 0 else at + 2
        else:
            offset = len(source)
            for end in ENDS[delimiter].finditer(source, opener.end()):
                if end.group() == delimiter or end.group() == "\n":
                    offset = end.end()
                    break
        yield opener.start(), offset


def signals(lines, eligible, path):
    """Yield first eligible matches and their physical line, including bounded continuations."""
    starts = []
    offset = 0
    for line in lines:
        starts.append(offset)
        offset += len(line) + 1
    source = "\n".join(lines)
    non_code = []
    stops = []
    for start, end in non_code_ranges(source):
        non_code.append(start)
        stops.append(end)
    groups = [(True, STRONG), (False, ORDINARY)]
    if path.endswith(".go"):
        groups.append((True, GO_HANDLERS))
    for strong, patterns in groups:
        for area, pattern in patterns.items():
            for match in pattern.finditer(source):
                region = bisect_right(non_code, match.start()) - 1
                if region >= 0 and match.start() < stops[region]:
                    continue
                first = bisect_right(starts, match.start()) - 1
                last = bisect_right(starts, match.end() - 1) - 1
                column = match.start() - starts[first]
                if eligible[first] is not None and column >= eligible[first] and last - first < MAX_LINES:
                    yield area, strong, first + 1
                    break
