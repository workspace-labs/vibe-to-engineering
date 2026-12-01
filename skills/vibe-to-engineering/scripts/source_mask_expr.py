"""Follow literal assignments and string assembly. Never treat arbitrary function arguments as values."""
from collections import defaultdict, deque
from typing import NamedTuple
import re

from source_mask_literals import adjacent_strings, bem_words, field_literals, is_separator


class Token(NamedTuple):
    value: str
    start: int
    end: int
    quote: str


TOKEN = re.compile(r"""//|--|/\*|===|!==|:=|=>|==|!=|<=|>=|\.=|<<|\+=|\?\?|\|\||\?:|->|[a-zA-Z_$][\w$]*|[0-9][\w]*|'''|""" +
                   '"""' + r"""|['"`]|\r\n|\r|\n|[^\s]""")
INTERPOLATED = re.compile(r"[$#]?\{\s*\$?([A-Za-z_]\w*)\s*\}|\$([A-Za-z_]\w*)")
JS_PATHS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
PHP_JOINS = ("implode", "join")
FORMAT_PERCENT = re.compile(r"%[s%]")
FORMAT_BRACE = re.compile(r"\{(?:[0-9]+)?\}|\{\{|\}\}")
FORMAT_CALLS = {
    (".py", "", "format"): FORMAT_BRACE,
    (".kt", "", "format"): FORMAT_PERCENT,
    (".rb", None, "format"): FORMAT_PERCENT,
    (".rb", "Kernel", "format"): FORMAT_PERCENT,
    (".php", None, "sprintf"): FORMAT_PERCENT,
    (".java", "String", "format"): FORMAT_PERCENT,
    (".cs", "String", "format"): FORMAT_BRACE,
    (".cs", "string", "format"): FORMAT_BRACE,
    (".go", "fmt", "sprintf"): FORMAT_PERCENT,
}
JOIN_CALLS = {
    (".py", "", "join"), (".kt", ")", "jointostring"), (".java", "String", "join"),
    (".cs", "String", "join"), (".cs", "string", "join"), (".go", "strings", "join"),
}
CALL_METHODS = {signature[2] for signature in set(FORMAT_CALLS) | JOIN_CALLS}
CALL_LANGUAGES = {signature[0] for signature in set(FORMAT_CALLS) | JOIN_CALLS}
HTTP_COMPONENTS = frozenset("""
    get head post put patch delete options trace connect
    utf-8 utf-16 utf-16le utf-16be utf-32 utf-32le utf-32be us-ascii
    application/json application/ld+json application/problem+json application/octet-stream
    application/x-www-form-urlencoded application/javascript application/xml application/pdf
    application/gzip application/zip application/wasm
    audio/aac audio/flac audio/mpeg audio/ogg audio/wav audio/webm
    font/otf font/ttf font/woff font/woff2
    image/avif image/bmp image/gif image/jpeg image/png image/svg+xml image/webp image/x-icon
    multipart/byteranges multipart/form-data multipart/mixed
    text/css text/csv text/event-stream text/html text/javascript text/markdown
    text/plain text/tab-separated-values text/xml
    video/mp4 video/mpeg video/ogg video/quicktime video/webm
""".split())
NAME = re.compile(r"[a-zA-Z_$][\w$]*\Z")
BRACKETS = {"(": ")", "[": "]", "{": "}"}
BREAK = {"\n", "\r", "\r\n"}
TYPE_PUNCTUATION = BREAK | {"<", ">", ".", ",", "[", "]", "|", "&"}
LIMIT = 140000
TOO_COMPLEX = "source exceeds masking complexity limit"
SUFFIX = re.compile(r"(?:secrets?|tokens?|api_?keys?|(?:access|public|private|signing|encryption|auth|session|service|"
                    r"client|anon|publishable|secret|app|master|stripe|license|ssh|aws|google|openai|github|"
                    r"twilio|sendgrid|firebase|supabase|azure|slack|mapbox)_?keys?|passwords?|passwds?|"
                    r"passphrases?|passcodes?|credentials?|authorization|(?:^|_)(?:pwd|pass|salt|pin(?:_code)?|jwt|psk|bearer))$")
QUALIFIER = re.compile(r"_?(?:v?\d+|prod|live|staging|dev|test|old|new|default|value|id|base)$")
PUBLIC_KEYS = re.compile(r"(?:^|_)(?:database|db|cache|query|sort|storage|foreign|primary|row)_keys?$")
META = re.compile(r"(?:^|_)(?:verify|check|is|has|can|use|get|load|read|fetch|validate|remove|delete|compare|"
                  r"allow|require|show|hide|generate|parse|hash|encrypt|decrypt|needs|supports)_", re.I)
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


# Uppercase source constants also name storage slots, UI fields and cache entries.
# Credential terms and common service names can occur anywhere in a compound key name.
KEY_WORDS = frozenset("""
    api access auth authorization certificate credential credentials encryption license
    master passwd password passphrase passcode pwd private public psk salt hmac oauth jwt bearer
    secret secrets session sign signing token tokens service client anon publishable
    app ssh smtp mailgun mailjet sendgrid postmark resend mailchimp stripe paypal square braintree adyen razorpay
    mapbox maps googlemaps maptiler tomtom google openai anthropic gemini huggingface cohere mistral groq
    openrouter deepseek aws amazon azure gcp
    digitalocean cloudflare firebase supabase twilio slack github gitlab
""".split())


def sensitive(name, setting=False):
    if len(name) > 256:
        return False
    leaf = name.rsplit(".", 1)[-1].strip().strip("$")
    snake = CAMEL.sub("_", leaf).replace("-", "_").lower()
    base = QUALIFIER.sub("", snake)
    if base != snake:
        base = QUALIFIER.sub("", base)
    if META.search(snake) or PUBLIC_KEYS.search(base):
        return False
    if leaf.isupper() and base.endswith("_key"):
        return setting or not KEY_WORDS.isdisjoint(base[:-4].split("_"))
    return bool(SUFFIX.search(base))


def setting_sensitive(name):
    return sensitive(name, setting=True)


def field_classifier(path):
    basename = path.rsplit("/", 1)[-1]
    if (path.endswith((".yaml", ".yml", ".ini", ".cfg", ".conf", ".properties", ".toml", ".json",
                       ".env", ".config", ".plist", ".xml", ".mk", ".txt", ".md", ".rst")) or basename.startswith(".env.")
            or "dockerfile" in basename or "makefile" in basename):
        return setting_sensitive
    return sensitive


def tokenize(text, path):
    tokens, comments = [], []
    multiline = path.endswith((".sh", ".sql", ".rb", ".php", ".yaml", ".yml", ".bash", ".zsh", ".json"))
    line_hash = path.endswith((".py", ".rb", ".sh", ".yaml", ".yml", ".toml", ".properties", ".bash", ".zsh"))
    at = 0
    jsx_tag = False
    while True:
        found = TOKEN.search(text, at)
        if not found:
            return tokens, comments
        value = found.group()
        start, at = found.span()
        quote = ""
        if path.endswith((".jsx", ".tsx")):
            if value == "<" and at < len(text) and (text[at].isalpha() or text[at] == "/"):
                wrapper = path.endswith(".tsx") and object_wrapper(tokens, len(tokens)-3, True)
                if not wrapper:
                    jsx_tag = "closing" if text[at] == "/" else "opening"
            elif value == ">" and jsx_tag:
                if jsx_tag == "opening" and text[start-1:start] != "/":
                    at = JSX_TEXT.match(text, at).end()
                jsx_tag = False
        if value in ("//", "/*") or line_hash and value == "#" or path.endswith(".sql") and value == "--":
            end = text.find("*/" if value == "/*" else "\n", at)
            at = len(text) if end < 0 else end + (2 if value == "/*" else 0)
            comments.append((start, at))
            continue
        if value == "/" and tokens and tokens[-1].value in ("=", "(", ",", "return", ":"):
            regexp = REGEXP.match(text, start)
            if regexp:
                at = regexp.end()
                continue
        lifetime = (RUST_LIFETIME.match(text, start) if value == "'" and path.endswith(".rs")
                    and tokens and tokens[-1].value == "&" else None)
        if lifetime:
            value, at = lifetime[0], lifetime.end()
        elif value[0] in "\"'`":
            quote = value
            stop = at
            while stop < len(text):
                if text.startswith(quote, stop):
                    break
                if text[stop] in "\r\n" and not multiline and len(quote) == 1:
                    # Only a template that started in an expression owns later lines.
                    if quote != "`" or not tokens or tokens[-1].value not in ("=", "(", ",", ":", "+", "return"):
                        break
                if text[stop] == "\\":
                    stop += 1
                stop += 1
            stop = min(stop, len(text))
            start = at
            value = text[start:stop]
            at = stop + (len(quote) if text.startswith(quote, stop) else 0)
        tokens.append(Token(value, start, start + len(value), quote))
        if len(tokens) > LIMIT:
            raise ValueError(TOO_COMPLEX)


RUST_LIFETIME = re.compile(r"'[A-Za-z_]\w*")
JSX_TEXT = re.compile(r"[^<{]*")
REGEXP = re.compile(r"/(?:\\[^\r\n]|\[(?:\\[^\r\n]|[^\]\\\r\n])*\]|[^/\\\[\r\n])+/[a-z]*")


def partners(tokens):
    stack, result = [], {}
    for i, t in enumerate(tokens):
        if t.quote:
            continue
        if t.value in BRACKETS:
            stack.append((i, BRACKETS[t.value]))
        elif stack and t.value == stack[-1][1]:
            j, _ = stack.pop()
            result[i], result[j] = j, i
    return result


def expression_bounds(tokens, pairs):
    """Compute each expression end once. Skip nested function and object bodies in constant time."""
    n = len(tokens)
    ends = [n] * (n + 1)
    for i in range(n-1, -1, -1):
        t = tokens[i]
        if not t.quote and t.value in BREAK | {";", ",", ")", "]", "}"}:
            ends[i] = i
        else:
            jump = pairs.get(i, i) + 1
            ends[i] = ends[jump] if jump > i else i
    return ends


class Expression(NamedTuple):
    parts: list  # ordered literal tokens and/or simple variable names
    joined: bool
    layout: tuple = ()  # when different, includes public syntax used to reconstruct the value


def literal_expression(tokens, start, end, path):
    parts = []
    joined = False
    # A function body, object literal, property lookup or ordinary function call supplies no literal here.
    i = start
    while i < end:
        t = tokens[i]
        v = t.value
        if t.quote:
            parts.append(t)
            if INTERPOLATED.search(v):
                joined = True
        elif v in ("+", "[", ",", "join", "concat"):
            if v == "[" and i > start and NAME.fullmatch(tokens[i-1].value):
                return None  # subscript looks up a value, its key is not the value
            if v in ("+", "join", "concat"):
                joined = True
        elif v == "." and path.endswith(".php"):
            joined = True
        elif (v == "." and path.endswith(".rb") and i+1 < end and not tokens[i+1].quote
              and tokens[i+1].value == "freeze"):
            i += 2
            if i+1 < end and tokens[i].value == "(" and tokens[i+1].value == ")":
                i += 2
            continue
        elif v in ("(", ")", "]", ".") or v in BREAK:
            if v == "." and (i+1 >= end or tokens[i+1].value not in ("join", "concat")):
                return None
        elif v and v[0].isdigit():
            parts.append(t)
        elif NAME.fullmatch(v):
            if i+1 < end and tokens[i+1].value == "(" or v in ("function", "async", "await", "return", "new"):
                return None
            if i+1 < end and tokens[i+1].quote and v.lower() in ("f", "r", "b", "u"):
                i += 1
                continue
            parts.append(v.lstrip("$"))
        else:
            return None
        i += 1
    return Expression(parts, joined) if parts else None


def interpolating_literal(token, previous, path):
    """Distinguish a template from ordinary text outside an assignment."""
    if token.quote == "`":
        return path.endswith(JS_PATHS)
    if path.endswith(".py"):
        return (previous is not None and previous.value.lower() in ("f", "rf", "fr")
                and previous.end == token.start - len(token.quote))
    if token.quote != '"':
        return False
    if path.endswith(".cs"):
        return previous is not None and previous.value == "$" and previous.end == token.start - 1
    if path.endswith(".rb"):
        return "#{" in token.value
    return path.endswith((".php", ".kt")) and "$" in token.value


def concat_expression(tokens, i, pairs, *, static=False):
    """Collect a simple receiver and successive concat calls as one expression."""
    start = i - 2
    receiver = tokens[start]
    if tokens[i-1].quote or tokens[i-1].value != "." or i+1 not in pairs or tokens[i+1].value != "(":
        return None
    if static:
        if receiver.quote or receiver.value not in ("String", "string"):
            return None
        if start and tokens[start-1].value == "." and (start < 2 or tokens[start-2].value != "System"):
            return None
        args = simple_parts(tokens, i+2, pairs[i+1])
        return Expression(args, True) if args else None
    if not (receiver.quote or NAME.fullmatch(receiver.value)) or start and tokens[start-1].value in (".", "->"):
        return None
    parts = [receiver if receiver.quote else receiver.value.lstrip("$")]
    while True:
        close = pairs[i+1]
        args = simple_parts(tokens, i+2, close)
        if args is None:
            return None
        parts.extend(args)
        tail = tokens[close+1:close+4]
        if (len(tail) != 3 or any(t.quote for t in tail) or
                tuple(t.value for t in tail) != (".", "concat", "(") or close+3 not in pairs):
            return Expression(parts, True)
        i = close+2


def simple_parts(tokens, start, end):
    """Collect flat literal or named arguments without walking nested calls."""
    parts = []
    for i in range(start, end):
        token = tokens[i]
        if token.quote or token.value and token.value[0].isdigit():
            parts.append(token)
        elif token.value == "," or token.value in BREAK:
            continue
        elif NAME.fullmatch(token.value):
            parts.append(token.value.lstrip("$"))
        else:
            return None
    return parts


def skip_breaks(tokens, start, end):
    while start < end and not tokens[start].quote and tokens[start].value in BREAK:
        start += 1
    return start


def matches(tokens, start, *values):
    if start < 0 or start + len(values) > len(tokens):
        return False
    return all(not token.quote and token.value == value
               for token, value in zip(tokens[start:start+len(values)], values))


def flat_arguments(tokens, start, end):
    """Accept a comma-delimited list of literals and local names, with an optional trailing comma."""
    parts = []
    for i in range(start, end, 2):
        token = tokens[i]
        if token.quote or token.value[0].isdigit():
            parts.append(token)
        elif NAME.fullmatch(token.value):
            parts.append(token.value.lstrip("$"))
        else:
            return None
        if i+1 < end and not matches(tokens, i+1, ","):
            return None
    return parts


def format_expression(template, arguments, placeholders):
    if not template.quote or not arguments:
        return None
    layout, fixed = [], []
    cursor, auto = 0, 0
    used = set()

    def keep_fixed(start, end):
        if end > start:
            text = template.value[start:end]
            part = Token(text, template.start+start, template.start+end, template.quote)
            layout.append(part)
            if not is_separator(text):
                fixed.append(part)

    for match in placeholders.finditer(template.value):
        keep_fixed(cursor, match.start())
        slot = match[0]
        if slot in ("%%", "{{", "}}"):
            layout.append(Token(slot[0], template.start+match.start(), template.start+match.end(), template.quote))
        else:
            if slot in ("%s", "{}"):
                index = auto
                auto += 1
            else:
                if len(slot) > len(str(len(arguments))) + 2:
                    return None
                index = int(slot[1:-1])
            if index >= len(arguments):
                return None
            used.add(index)
            layout.append(arguments[index])
        cursor = match.end()
    if len(used) != len(arguments):
        return None
    keep_fixed(cursor, len(template.value))
    return Expression([*arguments, *fixed], True, tuple(layout))


def join_call(tokens, pairs, owner, opening, end, lang):
    """Collect the value list and its literal separator in supported join signatures."""
    if lang == ".py":
        container = opening+1
        close = pairs.get(container)
        if (close is None or not (matches(tokens, container, "[") or matches(tokens, container, "("))
                or not (close+1 == end or close+2 == end and matches(tokens, close+1, ","))):
            return None
        separator = tokens[owner]
        parts = flat_arguments(tokens, container+1, close)
    elif lang == ".kt":
        container = pairs.get(owner, owner)
        if not matches(tokens, container-1, "listOf", "(") or end != opening+2:
            return None
        separator = tokens[opening+1]
        parts = flat_arguments(tokens, container+1, owner)
    elif lang == ".go":
        container = opening+4
        close = pairs.get(container)
        if (not matches(tokens, opening+1, "[", "]", "string", "{") or close is None
                or not matches(tokens, close+1, ",")
                or not (close+3 == end or close+4 == end and matches(tokens, close+3, ","))):
            return None
        separator = tokens[close+2]
        parts = flat_arguments(tokens, container+1, close)
    else:
        if opening+2 >= end or not matches(tokens, opening+2, ","):
            return None
        separator = tokens[opening+1]
        parts = flat_arguments(tokens, opening+3, end)
    if not separator.quote or not parts:
        return None
    layout = [parts[0]]
    for part in parts[1:]:
        layout.extend((separator, part))
    # The separator is syntax unless it contributes non-separator text to the value.
    if len(parts) > 1 and not is_separator(separator.value):
        parts.append(separator)
    return Expression(parts, True, tuple(layout))


def assembly_calls(tokens, lang):
    """Index known text-building expressions by source position for all usage positions."""
    if lang not in CALL_LANGUAGES:
        return {}
    pairs = partners(tokens)
    calls = {}
    for i, token in enumerate(tokens):
        if token.quote or i+1 not in pairs or not matches(tokens, i+1, "("):
            continue
        method = token.value.lower()
        opening = i+1
        end = pairs[opening]
        start = i
        if method == "%" and lang == ".py" and i and tokens[i-1].quote:
            start = i-1
            expr = format_expression(tokens[start], flat_arguments(tokens, opening+1, end), FORMAT_PERCENT)
        elif method in CALL_METHODS:
            owner = None
            if i >= 2 and matches(tokens, i-1, "."):
                start = i-2
                owner = "" if tokens[start].quote else tokens[start].value
            elif matches(tokens, i-1, "->") or matches(tokens, i-2, ":", ":"):
                continue
            signature = (lang, owner, method)
            placeholders = FORMAT_CALLS.get(signature)
            if placeholders is not None and owner == "":
                expr = format_expression(tokens[start], flat_arguments(tokens, opening+1, end), placeholders)
            elif placeholders is not None and opening+2 < end and matches(tokens, opening+2, ","):
                expr = format_expression(tokens[opening+1], flat_arguments(tokens, opening+3, end), placeholders)
            elif signature in JOIN_CALLS:
                expr = join_call(tokens, pairs, start, opening, end, lang)
                if owner == ")":
                    start = pairs.get(start, start)-1
            else:
                continue
        else:
            continue
        if expr:
            calls[tokens[start].start] = (tokens[end].end, expr)
    return calls


def php_join_expression(tokens, i, pairs):
    """Read implode(separator, [pieces]) and its join alias."""
    opening = i + 1
    close = pairs.get(opening, opening)
    if (close == opening or tokens[opening].value != "(" or
            i and tokens[i-1].value == "->" or i >= 2 and tokens[i-2].value == tokens[i-1].value == ":"):
        return None
    start = skip_breaks(tokens, opening+1, close)
    sep = None
    if start < close:
        after = skip_breaks(tokens, start+1, close)
        if after < close and not tokens[after].quote and tokens[after].value == ",":
            token = tokens[start]
            if not token.quote and not NAME.fullmatch(token.value):
                return None
            sep = token if token.quote else token.value.lstrip("$")
            start = skip_breaks(tokens, after+1, close)
    if start >= close or tokens[start].quote:
        return None
    long_array = tokens[start].value.lower() == "array"
    if long_array:
        start = skip_breaks(tokens, start+1, close)
    if start >= close or tokens[start].quote or tokens[start].value != ("(" if long_array else "[") or start not in pairs:
        return None
    end = pairs[start]
    tail = skip_breaks(tokens, end+1, close)
    if tail < close and not tokens[tail].quote and tokens[tail].value == ",":
        tail = skip_breaks(tokens, tail+1, close)
    if tail != close:
        return None
    parts = simple_parts(tokens, start+1, end)
    if not parts:
        return None
    if sep is not None and len(parts) > 1:
        parts = [parts[0], *(part for piece in parts[1:] for part in (sep, piece))]
    return Expression(parts, True)


def php_constant(tokens, i, pairs):
    opening = i + 1
    close = pairs.get(opening, opening)
    if close == opening or tokens[opening].quote or tokens[opening].value != "(":
        return None
    name = skip_breaks(tokens, opening+1, close)
    if name == close or not tokens[name].quote or not NAME.fullmatch(tokens[name].value):
        return None
    separator = skip_breaks(tokens, name+1, close)
    if separator == close or tokens[separator].quote or tokens[separator].value != ",":
        return None
    start = skip_breaks(tokens, separator+1, close)
    if start == close or not tokens[start].quote or skip_breaks(tokens, start+1, close) != close:
        return None
    return tokens[name].value, Expression([tokens[start]], False)


def joined_lines(tokens, path, pairs):
    """Keep plus chains that continue onto the next physical line."""
    kept = []
    closings = []
    python = path.endswith(".py")
    for i, token in enumerate(tokens):
        partner = pairs.get(i, i)
        if python and partner > i:
            closings.append(partner)
        elif closings and closings[-1] == i:
            closings.pop()
        if not token.quote and token.value in BREAK and i:
            prev = tokens[i-1]
            if not prev.quote and prev.value == "+" and (not python or closings):
                continue
            if python and closings and i+1 < len(tokens) and not tokens[i+1].quote and tokens[i+1].value == "+":
                continue
        kept.append(token)
    return kept


def annotation_name(tokens, end, pairs, *, angles=0, declaration=False):
    """Find the name in a declaration ending with a Python or TypeScript annotation."""
    i = end - 1
    while i >= 0:
        token = tokens[i]
        value = token.value
        if token.quote or not angles and value in BREAK or value in ("=", ";", "=>", ">="):
            break
        opening = pairs.get(i, i)
        if opening < i:
            i = opening - 1
            continue
        if value == ">":
            angles += 1
        elif value == "<" and angles:
            angles -= 1
        elif not angles:
            if value == ":" and i and not tokens[i-1].quote and NAME.fullmatch(tokens[i-1].value):
                if declaration and (i < 2 or tokens[i-2].quote or tokens[i-2].value not in ("const", "let", "var")):
                    return None
                return tokens[i-1].value
            if not NAME.fullmatch(value) and value not in (".", "|", "&", "?"):
                break
        i -= 1
    return None


def split_generic_assignments(tokens, pairs):
    """Split a compact generic declaration's closing angle and assignment."""
    result = []
    for i, token in enumerate(tokens):
        if not token.quote and token.value == ">=" and annotation_name(tokens, i, pairs, angles=1, declaration=True):
            boundary = token.start + 1
            result.extend((Token(">", token.start, boundary, ""), Token("=", boundary, token.end, "")))
        else:
            result.append(token)
    return result


def after_type_arguments(tokens, start, end):
    """Skip a simple type assertion or generic wrapper argument."""
    depth = 0
    for i in range(start, end):
        token = tokens[i]
        value = token.value
        if token.quote or not (NAME.fullmatch(value) or value in TYPE_PUNCTUATION):
            break
        if value == "<":
            depth += 1
        elif value == ">":
            depth -= 1
            if not depth:
                return skip_breaks(tokens, i+1, end)
    return end


def object_wrapper(tokens, start, typescript):
    return (matches(tokens, start, "Object", ".", "freeze") or
            typescript and matches(tokens, start, "Object", ".", "seal"))


def object_opening(tokens, start, end, typescript, assertions):
    """Find an object literal inside grouping, an assertion or an object wrapper."""
    while start < end:
        token = tokens[start]
        if token.quote:
            break
        if token.value == "{":
            return token.start
        if token.value in BREAK or token.value == "(":
            start += 1
            continue
        if assertions and token.value == "<":
            start = after_type_arguments(tokens, start, end)
            continue
        if object_wrapper(tokens, start, typescript):
            opening = skip_breaks(tokens, start+3, end)
            if typescript and matches(tokens, opening, "<"):
                opening = after_type_arguments(tokens, opening, end)
            if opening < end and matches(tokens, opening, "("):
                start = opening+1
                continue
        break
    return None


def resolved_pieces(expr, definitions, remaining):
    """Resolve local literals, bounding expansion of flat call arguments as they are read."""
    pieces = []
    has_string = False
    added = 0
    bounded = bool(expr.layout)
    if bounded and sum(len(part.value) for part in expr.layout if isinstance(part, Token)) > remaining:
        raise ValueError(TOO_COMPLEX)

    def append(value):
        nonlocal added
        if bounded:
            added += max(1, len(value))
            if added > remaining:
                raise ValueError(TOO_COMPLEX)
        pieces.append(value)

    def expand(name):
        nonlocal has_string
        defs = definitions.get(name, ())
        if len(defs) == 1:
            for literal in defs[0].parts:
                if isinstance(literal, Token):
                    has_string |= bool(literal.quote)
                    append(literal.value)

    for part in expr.layout or expr.parts:
        if isinstance(part, str):
            expand(part)
        else:
            has_string |= bool(part.quote)
            pos = 0
            for ref in INTERPOLATED.finditer(part.value):
                append(part.value[pos:ref.start()])
                expand(ref[1] or ref[2])
                pos = ref.end()
            append(part.value[pos:])
    return pieces, has_string, added if bounded else sum(map(len, pieces))


def bindings(text, path, suspicious, assembled, hide):
    tokens, comments = tokenize(text, path)
    php = path.endswith(".php")
    # Continuation operators bind across physical lines in these expression languages.
    if path.endswith((".js", ".jsx", ".ts", ".tsx", ".php", ".java", ".rs", ".kt", ".cs")):
        infix = {"?", "??", ":", ".", "+", ".=", "+=", "&", "<<"}
        tokens = [t for i,t in enumerate(tokens)
                  if t.quote or t.value not in BREAK or not (i and tokens[i-1].value in infix or
                                                              i+1 < len(tokens) and tokens[i+1].value in infix)]
    field_name = field_classifier(path)
    pairs = partners(tokens)
    typescript = path.endswith((".ts", ".tsx"))
    if typescript:
        normalized = split_generic_assignments(tokens, pairs)
        if len(normalized) != len(tokens):
            tokens = normalized
            pairs = partners(tokens)
    if path.endswith(".py"):
        adjacent_strings(tokens, pairs, suspicious, assembled, hide)
    if path.endswith((".py", ".rb", ".go")):
        tokens = joined_lines(tokens, path, pairs)
        pairs = partners(tokens)
    significant = [t for t in tokens if t.quote or t.value not in BREAK]
    language = "." + path.rsplit(".", 1)[-1] if "." in path else ""
    calls = assembly_calls(significant, language)
    ends = expression_bounds(tokens, pairs)
    definitions, jobs, grouped = defaultdict(list), [], defaultdict(list)
    candidates = [expr for _, expr in calls.values()]
    n = len(tokens)
    visits = 0
    append_receivers = {}
    object_owners = {}
    bound_php_joins = set()
    javascript = path.endswith(JS_PATHS)
    annotated = typescript or path.endswith((".py", ".kt"))
    go = path.endswith(".go")
    csharp = path.endswith(".cs")
    joined_lists = set()
    for j,t in enumerate(significant):
        if t.quote or t.value != "join" or j < 2 or significant[j-1].value != ".":
            continue
        owner = significant[j-2]
        if not owner.quote:
            joined_lists.add(owner.value)
        if (owner.quote or path.endswith(".py")) and j+2 < len(significant) and significant[j+1].value == "(":
            joined_lists.add(significant[j+2].value)
    for i, op in enumerate(tokens[:-1]):
        if php and not op.quote and op.value.lower() == "define":
            binding = php_constant(tokens, i, pairs)
            if binding:
                name, expr = binding
                definitions[name].append(expr)
                if field_name(name):
                    jobs.append(expr)
                continue
        if not i or op.quote:
            continue
        prev = tokens[i-1]
        lhs = prev.value
        if op.value in ("=", ":=", ":", "+=", ".=", "<<"):
            typed = annotation_name(tokens, i, pairs) if op.value == "=" and annotated else None
            if typed is not None:
                lhs = typed
            elif lhs == "]" and i >= 3 and tokens[i-2].quote:
                lhs = tokens[i-2].value
            elif lhs == "]" and i >= 4 and tokens[i-3].value == ":" and tokens[i-4].value == "[":
                lhs = tokens[i-2].value
            elif lhs == "}" and i-1 in pairs:
                left = pairs[i-1]-1
                lhs = tokens[left].value if left >= 0 else ""
            elif (op.value == "=" and i >= 5 and tokens[i-4].value == ":" and tokens[i-3].value == "&"
                  and tokens[i-2].value.startswith("'")):
                lhs = tokens[i-5].value
            elif op.value == "=" and i >= 4 and tokens[i-3].value == ":" and tokens[i-2].value == "&":
                lhs = tokens[i-4].value
            elif op.value == "=" and go and i >= 2 and lhs == "string":
                lhs = tokens[i-2].value
            elif i >= 3 and tokens[i-2].value == ":":
                lhs = tokens[i-3].value
            elif go and i >= 3 and tokens[i-3].value in ("const", "var") and NAME.fullmatch(tokens[i-2].value):
                lhs = tokens[i-2].value
        elif op.value == "=>" and (prev.quote or i >= 2 and tokens[i-2].value == ":"):
            pass
        elif prev.value == "define" and i >= 2 and tokens[i-2].value == "#":
            lhs = op.value
        elif ((op.value in ("push", "append") or csharp and op.value == "Append")
              and i >= 2 and prev.value == "." and tokens[i+1].value == "("):
            lhs = append_receivers.get(i-2, tokens[i-2].value)
            end = pairs.get(i+1)
            if end is not None:
                append_receivers[end] = lhs
            expr = literal_expression(tokens,i+2,end,path) if end is not None else None
            if expr:
                if lhs in joined_lists or csharp or op.value == "append" and path.endswith((".java", ".kt")):
                    grouped[lhs].append(expr)
                definitions[lhs].append(expr)
            continue
        else:
            continue
        if not lhs or len(lhs) > 256 or not (NAME.fullmatch(lhs.lstrip("$")) or field_name(lhs)):
            continue
        start = i + 1
        while start < n and tokens[start].value in BREAK:
            start += 1
        end = ends[start]
        if javascript and op.value == "=" and NAME.fullmatch(lhs):
            opening = object_opening(tokens, start, end, typescript, language == ".ts")
            if opening is not None:
                object_owners[opening] = lhs
        # Check only top-level fallback branches. Arguments inside checkRole(...) and
        # selectors in env["API_KEY"] never become source definitions to trace.
        indexed_env = (prev.value == "]" and i >= 4 and tokens[i-3].value == "["
                       and tokens[i-4].value.lower() in ("env", "environ"))
        env_assignment = (indexed_env or i >= 2 and tokens[i-2].value.lower() in ("export", "set", "env", "arg")
                          or i >= 3 and tokens[i-2].value == "." and tokens[i-3].value.lower() in ("env", "environ"))
        named_key = field_name(lhs) or env_assignment and setting_sensitive(lhs)
        key = named_key
        fallback = None
        conditional = False
        cursor = start
        while cursor < end:
            visits += 1
            if visits > max(8192, 12*n):
                raise ValueError(TOO_COMPLEX)
            item = tokens[cursor]
            if key and not item.quote and item.value == "?":
                conditional = True
            if (conditional and item.value in ("?", ":") and not item.quote and cursor+1 < end
                    and tokens[cursor+1].quote):
                hide(tokens[cursor+1].start,tokens[cursor+1].end)
            if not item.quote and item.value in ("??", "||", "?:", "or"):
                fallback = cursor + 1
            if fallback is None:
                if item.quote or NAME.fullmatch(item.value):
                    env_member = (cursor >= start + 2 and tokens[cursor-1].value == "."
                                  and tokens[cursor-2].value.lower() in ("env", "environ"))
                    if field_name(item.value) or env_member and setting_sensitive(item.value):
                        key = True
                if (cursor > start and item.value in ("[", "(") and cursor+1 < end and tokens[cursor+1].quote
                        and tokens[cursor-1].value.lower() in ("env","environ","getenv","getenvironmentvariable")
                        and setting_sensitive(tokens[cursor+1].value)):
                    key = True
            cursor = max(cursor, pairs.get(cursor,cursor)) + 1
        rhs = fallback if fallback is not None else start
        call = calls.get(tokens[rhs].start) if rhs < end else None
        expr = call[1] if call is not None and tokens[end-1].end == call[0] else None
        if php and rhs < end and not tokens[rhs].quote and tokens[rhs].value.lower() in PHP_JOINS:
            expr = php_join_expression(tokens, rhs, pairs)
            if expr:
                bound_php_joins.add(rhs)
        if expr is None:
            expr = literal_expression(tokens, rhs, end, path)
        if expr is None:
            continue
        name = lhs.lstrip("$")
        definitions[name].append(expr)
        if named_key or fallback is not None and key:
            jobs.append(expr)
        if expr.joined and (call is None or expr is not call[1]):
            candidates.append(expr)
        if start < end and tokens[start].value in ("[","(") and not tokens[start].quote and name not in joined_lists:
            continue
        if (op.value in ("+=", ".=", "<<") or
                op.value == "=" and start+1 < end and tokens[start].value == lhs and tokens[start+1].value == "+"):
            grouped[name] = definitions[name]

    # Check unassigned assemblies, including a call's argument or a returned array.
    bound_templates = {part.start for expr in candidates for part in expr.parts
                       if isinstance(part, Token) and part.quote}
    has_concat = path.endswith(JS_PATHS + (".java", ".rb"))
    for i,t in enumerate(tokens):
        if (t.quote and t.start not in bound_templates and interpolating_literal(t, tokens[i-1] if i else None, path)
                and INTERPOLATED.search(t.value)):
            candidates.append(Expression([t], True))
        if i >= 2 and not t.quote and (has_concat and t.value == "concat" or csharp and t.value == "Concat"):
            expr = concat_expression(tokens, i, pairs, static=csharp)
            if expr:
                candidates.append(expr)
        if php and i not in bound_php_joins and not t.quote and t.value.lower() in PHP_JOINS:
            expr = php_join_expression(tokens, i, pairs)
            if expr:
                candidates.append(expr)
        if i and not t.quote and i+1 < n and (t.value == "+" or php and t.value == "."):
            if i >= 2 and not tokens[i-2].quote and tokens[i-2].value == t.value:
                continue
            end = i+2
            while end+1 < n and not tokens[end].quote and tokens[end].value == t.value:
                end += 2
            expr = literal_expression(tokens, i-1,end,path)
            if expr:
                candidates.append(expr)
        if t.value == "[" and not t.quote and i in pairs:
            close = pairs[i]
            if close+2 < n and tokens[close+1].value == "." and tokens[close+2].value == "join":
                expr = literal_expression(tokens,i,close+1,path)
                if expr:
                    candidates.append(expr)
    for exprs in grouped.values():
        if len(exprs) > 1:
            candidates.append(Expression([p for e in exprs for p in e.parts], True))

    def separator_binding(name):
        defs = definitions.get(name, ())
        if len(defs) == 1 and len(defs[0].parts) == 1:
            part = defs[0].parts[0]
            if isinstance(part, Token) and part.quote and is_separator(part.value):
                return part
        return None

    field_literals(significant, object_owners, field_name, suspicious, assembled, separator_binding, hide,
                   max(32768, 20*len(text)), TOO_COMPLEX)
    work_limit = max(32768, 20*len(text))
    work = 0
    inferred = []
    for expr in candidates:
        pieces, has_string, size = resolved_pieces(expr, definitions, work_limit-work)
        work += size
        if work > work_limit:
            raise ValueError(TOO_COMPLEX)
        if pieces and has_string:
            # Keep exact spelling for known key shapes. Check the joined values
            # separately so separators cannot split the spelling evidence.
            values = bem_words(pieces) or [piece for piece in pieces if piece and not is_separator(piece)]
            # Public HTTP metadata can look opaque after its original boundaries disappear.
            if (expr.layout and values
                    and all(value.isascii() and value.lower() in HTTP_COMPONENTS and not suspicious(value)
                            for value in values)):
                continue
            if assembled(values) or (values != pieces and assembled(pieces, word_parts=values)):
                inferred.append(expr)
    seen, expanded = set(), set()
    # Visit explicit credentials first so they keep full exact-value masking
    # even when the same definition also participates in an inferred join.
    for queue, explicit in ((jobs, True), (inferred, False)):
        pending = deque(queue)
        while pending:
            expr = pending.popleft()
            if id(expr) in seen:
                continue
            seen.add(id(expr))
            for part in expr.parts:
                if isinstance(part,str):
                    if part not in expanded:
                        expanded.add(part)
                        pending.extend(definitions.get(part, ()))
                else:
                    # Shell and CI variable references contain no literal credential.
                    if not VARIABLE.fullmatch(part.value):
                        hide(part.start, part.end, repeat=explicit or not is_separator(part.value))
                    for ref in INTERPOLATED.finditer(part.value):
                        name = ref[1] or ref[2]
                        if name not in expanded:
                            expanded.add(name)
                            pending.extend(definitions.get(name, ()))
    return tokens, comments


VARIABLE = re.compile(r"\$(?:\w+|\{[^{}]+\}|\{\{[^{}]+\}\})")
