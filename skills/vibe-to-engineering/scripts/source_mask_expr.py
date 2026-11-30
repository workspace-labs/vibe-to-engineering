"""Track literal fragments and local names through simple source expressions, without executing code."""
from collections import defaultdict, deque
from typing import NamedTuple
import re


class Token(NamedTuple):
    value: str
    start: int
    end: int
    quote: str


# Numeric pieces are tokens too. Physical newlines delimit unbracketed statements.
TOKEN = re.compile(r"""[a-zA-Z_$][\w$]*|[0-9][\w]*|'''|""" + '"""' + r"""|['"`]|\r\n|\r|\n|:=|=>|==|!=|<=|>=|\+=|[^\s]""")
INTERPOLATED = re.compile(r"\$\{?([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\}")
NAME = re.compile(r"[a-zA-Z_$][\w$]*\Z")
SENSITIVE = re.compile(r"secret|passw(?:or)?d|passwd|passphrase|passcode|credential|api[_ .-]?key|access[_ .-]?key|"
                       r"(?:public|private|signing|encryption|auth|session|service|client|anon|publishable)[_ .-]?key|"
                       r"token|authorization|(?:^|[_ .-])(?:pwd|pass|salt|pin|key|jwt|psk|bearer)(?:$|[_ .-])", re.I)
ORDINARY_KEYS = {"querykey", "foreignkey", "sortkey", "primarykey", "cachekey", "monkey", "hotkey"}
BRACKETS = {"(": ")", "[": "]", "{": "}"}
CLOSING = set(BRACKETS.values())
BREAK = {"\n", "\r", "\r\n"}
CONFIG = (".yaml", ".yml", ".toml", ".ini", ".conf", ".cfg", ".properties", ".env", ".sh", ".bash", ".zsh")
LIMIT = 140000
TOO_COMPLEX = "source exceeds masking complexity limit"


def sensitive(name):
    return (len(name) <= 256 and name.lower().replace("_", "") not in ORDINARY_KEYS
            and SENSITIVE.search(name) is not None)


def tokenize(text, multiline=False):
    tokens = []
    at = 0
    while True:
        found = TOKEN.search(text, at)
        if not found:
            return tokens
        value = found.group()
        start, at = found.span()
        quote = ""
        if value[0] in "\"'`":
            quote = value
            stop = at
            while stop < len(text):
                if text.startswith(quote, stop):
                    break
                if not multiline and text[stop] in "\r\n" and len(quote) == 1 and quote != "`":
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


def rhs(tokens, start):
    """Indices of one assignment's expression. Refuse pathologically nested overlapping expressions."""
    stack = []
    previous = ""
    at = start
    while at < len(tokens):
        token = tokens[at]
        if not token.quote:
            value = token.value
            if value in BRACKETS:
                stack.append(BRACKETS[value])
            elif value in CLOSING:
                if not stack or stack[-1] != value:
                    break
                stack.pop()
            elif not stack:
                if value in (";", ",", "#", "//") or (
                        value in BREAK and previous not in ("+", "\\", "=", ":=", ":") and at != start):
                    break
        previous = token.value
        at += 1
        if at - start > LIMIT:
            raise ValueError(TOO_COMPLEX)
    return at


def bindings(text, path, suspicious, hide):
    tokens = tokenize(text, path.endswith((".sh", ".zsh", ".bash", ".sql", ".rb", ".php", ".yaml", ".yml", ".json")))
    by_name = defaultdict(list)
    jobs = []
    assemblies = []
    work = 0
    config = path.endswith(CONFIG)
    for i, token in enumerate(tokens[:-1]):
        if token.quote or not i:
            continue
        if token.value in ("=", ":=", ":", "+="):
            name = tokens[i - 1].value
            if name == "]" and i >= 3 and tokens[i-2].quote and tokens[i-3].value == "[":
                name = tokens[i-2].value
        elif token.value == "=>" and (tokens[i-1].quote or i >= 2 and tokens[i-2].value == ":"):
            name = tokens[i-1].value
        elif tokens[i - 1].value == "define" and i > 1 and tokens[i - 2].value == "#":
            name = token.value
        else:
            continue
        # A trailing type annotation in TS/Kotlin/Python, e.g. token: string = "...",
        # supplies the same value to both bindings. Taint the type-labelled RHS too.
        first = i + 1
        end = rhs(tokens, first)
        work += end - first
        if work > max(8192, 12 * len(tokens)):
            raise ValueError(TOO_COMPLEX)
        literals, refs = [], set()
        for j in range(first, end):
            item = tokens[j]
            value = item.value
            if item.quote:
                # A literal naming an environment setting is a lookup, not its value.
                lookup = (j >= 2 and tokens[j-1].value in ("[", "(")
                          and tokens[j-2].value in ("env", "ENV", "environ", "getenv", "getEnv"))
                if not lookup:
                    literals.append(item)
                for ref in INTERPOLATED.finditer(value):
                    refs.add((ref.group(1) or ref.group(2)).lstrip("$"))
            elif NAME.fullmatch(value):
                refs.add(value.lstrip("$"))
            elif value and value[0].isdigit():
                literals.append(item)
        identifier = name.lstrip("$")
        if len(identifier) <= 256:
            by_name[identifier].append((first, end, literals, refs))
        parts = (first, end, literals, refs)
        if sensitive(name):
            jobs.append(parts)
        elif any(not t.quote and t.value in ("+", "[", "join", "concat") or
                 t.quote and INTERPOLATED.search(t.value) for t in tokens[first:end]):
            assemblies.append(parts)

    # Follow simple local aliases in both directions. This also catches a provider prefix
    # and suffix stored in unrelatedly named constants and assembled under a neutral name.
    for parts in assemblies:
        first, end, literals, refs = parts
        pieces = []
        contains_object = False
        for item in tokens[first:end]:
            if not item.quote and item.value in ("{", ":"):
                contains_object = True
                break
            if item.quote:
                pos = 0
                for match in INTERPOLATED.finditer(item.value):
                    pieces.append(item.value[pos:match.start()])
                    defs = by_name.get(match[1] or match[2], ())
                    if len(defs) == 1 and len(defs[0][2]) == 1:
                        pieces.append(defs[0][2][0].value)
                    pos = match.end()
                pieces.append(item.value[pos:])
            else:
                defs = by_name.get(item.value.lstrip("$"), ())
                if len(defs) == 1 and len(defs[0][2]) == 1:
                    pieces.append(defs[0][2][0].value)
        if not contains_object and pieces:
            size = sum(map(len, pieces))
            work += size // 8
            if size > max(4096, 2 * len(text)) or work > max(8192, 4 * len(text)):
                raise ValueError(TOO_COMPLEX)
            if suspicious("".join(pieces)):
                jobs.append(parts)
    # A return or call can assemble literals and local constants without assigning the
    # result. Link each fragment back to its binding before marking the original source.
    run = []

    def examine_run():
        nonlocal work
        if len(run) > 1:
            size = sum(len(value) for _, value, _ in run)
            work += size // 8
            if size > max(4096, 2 * len(text)) or work > max(8192, 6 * len(text)):
                raise ValueError(TOO_COMPLEX)
            if suspicious("".join(value for _, value, _ in run)):
                for part, _, binding in run:
                    if binding is None:
                        hide(part.start, part.end)
                    else:
                        jobs.append(binding)
        run.clear()

    for item in tokens:
        defs = by_name.get(item.value, ()) if not item.quote else ()
        if item.quote:
            run.append((item, item.value, None))
        elif len(defs) == 1 and len(defs[0][2]) == 1:
            run.append((item, defs[0][2][0].value, defs[0]))
        elif item.value not in BREAK and item.value not in (",", "+", "."):
            examine_run()
    examine_run()
    seen = set()
    pending = deque(jobs)
    while pending:
        first, end, literals, refs = pending.popleft()
        if first in seen:
            continue
        seen.add(first)
        for item in literals:
            hide(item.start, item.end)
        if config and first < end and not tokens[first].quote:
            item = tokens[first]
            if (NAME.fullmatch(item.value) and item.value not in by_name
                    and not item.value.startswith("$")):
                hide(item.start, item.end)
        for name in refs:
            pending.extend(by_name.pop(name, ()))
    return tokens
