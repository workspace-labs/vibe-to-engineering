"""Follow literal assignments and string assembly. Never treat arbitrary function arguments as values."""
from collections import defaultdict, deque
from typing import NamedTuple
import re


class Token(NamedTuple):
    value: str
    start: int
    end: int
    quote: str


TOKEN = re.compile(r"""//|--|/\*|===|!==|:=|=>|==|!=|<=|>=|\+=|\?\?|\|\||\?:|->|[a-zA-Z_$][\w$]*|[0-9][\w]*|'''|""" +
                   '"""' + r"""|['"`]|\r\n|\r|\n|[^\s]""")
INTERPOLATED = re.compile(r"\$\{?([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\}")
NAME = re.compile(r"[a-zA-Z_$][\w$]*\Z")
BRACKETS = {"(": ")", "[": "]", "{": "}"}
BREAK = {"\n", "\r", "\r\n"}
LIMIT = 140000
TOO_COMPLEX = "source exceeds masking complexity limit"
SUFFIX = re.compile(r"(?:secrets?|tokens?|api_?keys?|(?:access|public|private|signing|encryption|auth|session|service|"
                    r"client|anon|publishable)_?keys?|passwords?|passwds?|passphrases?|passcodes?|credentials?|"
                    r"authorization|(?:^|_)(?:pwd|pass|salt|pin|jwt|psk|bearer))$", re.I)
META = re.compile(r"(?:^|_)(?:verify|check|is|has|can|use|get|load|read|fetch|validate|remove|delete|compare|"
                  r"allow|require|show|hide|generate|parse|hash|encrypt|decrypt|needs|supports)_", re.I)
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def sensitive(name):
    if len(name) > 256:
        return False
    leaf = re.split(r"[.]", name)[-1].strip().strip("$")
    snake = CAMEL.sub("_", leaf).replace("-", "_").lower()
    return bool(SUFFIX.search(snake)) and not META.search(snake)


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
        if value[0] in "\"'`":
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


def literal_expression(tokens, start, end, pairs):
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
            joined = True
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


def bindings(text, path, suspicious, hide):
    tokens, comments = tokenize(text, path)
    pairs = partners(tokens)
    ends = expression_bounds(tokens, pairs)
    definitions, jobs, grouped = defaultdict(list), [], defaultdict(list)
    candidates = []
    n = len(tokens)
    visits = 0
    for i, op in enumerate(tokens[:-1]):
        if not i or op.quote:
            continue
        prev = tokens[i-1]
        lhs = prev.value
        if op.value in ("=", ":=", ":", "+="):
            if lhs == "]" and i >= 3 and tokens[i-2].quote:
                lhs = tokens[i-2].value
            elif lhs == "]" and i >= 4 and tokens[i-3].value == ":" and tokens[i-4].value == "[":
                lhs = tokens[i-2].value
            elif lhs == "}" and i-1 in pairs:
                left = pairs[i-1]-1
                lhs = tokens[left].value if left >= 0 else ""
            elif i >= 3 and tokens[i-2].value == ":":
                lhs = tokens[i-3].value
            elif i >= 3 and tokens[i-3].value in ("const", "var") and NAME.fullmatch(tokens[i-2].value):
                lhs = tokens[i-2].value
        elif op.value == "=>" and (prev.quote or i >= 2 and tokens[i-2].value == ":"):
            pass
        elif prev.value == "define" and i >= 2 and tokens[i-2].value == "#":
            lhs = op.value
        elif op.value in ("push", "append") and i >= 2 and prev.value == "." and tokens[i+1].value == "(":
            lhs = tokens[i-2].value
            end = pairs.get(i+1)
            expr = literal_expression(tokens,i+2,end,pairs) if end is not None else None
            if expr:
                grouped[lhs].append(expr)
                definitions[lhs].append(expr)
            continue
        else:
            continue
        if not lhs or len(lhs) > 256 or not (NAME.fullmatch(lhs.lstrip("$")) or sensitive(lhs)):
            continue
        start = i + 1
        while start < n and tokens[start].value in BREAK:
            start += 1
        end = ends[start]
        # Check only top-level fallback branches. Arguments inside checkRole(...) and
        # selectors in env["API_KEY"] never become source definitions to trace.
        key = sensitive(lhs)
        fallback = None
        cursor = start
        while cursor < end:
            visits += 1
            if visits > max(8192, 12*n):
                raise ValueError(TOO_COMPLEX)
            item = tokens[cursor]
            if not item.quote and item.value in ("??", "||", "?:", "or"):
                fallback = cursor + 1
            if fallback is None:
                if (item.quote or NAME.fullmatch(item.value)) and sensitive(item.value):
                    key = True
                if (cursor > start and item.value in ("[", "(") and cursor+1 < end and tokens[cursor+1].quote
                        and tokens[cursor-1].value.lower() in ("env","environ","getenv","getenvironmentvariable")
                        and sensitive(tokens[cursor+1].value)):
                    key = True
            cursor = max(cursor, pairs.get(cursor,cursor)) + 1
        expr = literal_expression(tokens,fallback if fallback is not None else start,end,pairs)
        if expr is None:
            continue
        name = lhs.lstrip("$")
        definitions[name].append(expr)
        if sensitive(lhs) or fallback is not None and key:
            jobs.append(expr)
        if expr.joined:
            candidates.append(expr)
        if op.value == "+=":
            grouped[name] = definitions[name]

    # Check unassigned assemblies, including a call's argument or a returned array.
    for i,t in enumerate(tokens):
        if i and t.value == "+" and not t.quote and i+1 < n:
            if i >= 2 and tokens[i-2].value == "+":
                continue
            end = i+2
            while end+1 < n and tokens[end].value == "+":
                end += 2
            expr = literal_expression(tokens, i-1,end,pairs)
            if expr:
                candidates.append(expr)
        if t.value == "[" and not t.quote and i in pairs:
            close = pairs[i]
            if close+2 < n and tokens[close+1].value == "." and tokens[close+2].value == "join":
                expr = literal_expression(tokens,i,close+1,pairs)
                if expr:
                    candidates.append(expr)
    for exprs in grouped.values():
        if len(exprs) > 1:
            candidates.append(Expression([p for e in exprs for p in e.parts], True))
    work = 0
    for expr in candidates:
        pieces = []
        for part in expr.parts:
            if isinstance(part,str):
                defs = definitions.get(part, ())
                if len(defs) == 1:
                    pieces.extend(p.value for p in defs[0].parts if isinstance(p,Token))
            else:
                pos = 0
                for ref in INTERPOLATED.finditer(part.value):
                    pieces.append(part.value[pos:ref.start()])
                    defs = definitions.get(ref[1] or ref[2], ())
                    if len(defs) == 1:
                        pieces.extend(p.value for p in defs[0].parts if isinstance(p,Token))
                    pos = ref.end()
                pieces.append(part.value[pos:])
        size = sum(map(len,pieces))
        work += size
        if work > max(32768, 20*len(text)):
            raise ValueError(TOO_COMPLEX)
        if pieces and suspicious("".join(pieces)):
            jobs.append(expr)
    seen, expanded = set(), set()
    pending = deque(jobs)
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
                    hide(part.start,part.end)
                for ref in INTERPOLATED.finditer(part.value):
                    name = ref[1] or ref[2]
                    if name not in expanded:
                        expanded.add(name)
                        pending.extend(definitions.get(name, ()))
    return tokens, comments


VARIABLE = re.compile(r"\$(?:\w+|\{[^{}]+\}|\{\{[^{}]+\}\})")
