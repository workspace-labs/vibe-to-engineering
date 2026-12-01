"""Mask a complete decoded file before selecting ranges or searching. No I/O and no evaluation."""
import base64
import binascii
import os
import re
from bisect import bisect_right
from itertools import chain
from urllib.parse import unquote

from source_mask_expr import bindings, field_classifier
from source_mask_context import addresses, calls_and_comparisons, opaque_contexts
from source_mask_formats import config_values, direct_values, markup_values, permission_literals, repeated_config, sql_values
from source_mask_shapes import SHAPES
from source_mask_public import public_literals
from source_mask_random import opaque_join, opaque_text, short_fragment, spelled_words, wordlike

HIDDEN = "<hidden value>"
PROVIDER = re.compile(r"\b(?:ASIA[A-Z0-9]{16}|glpat-[\w-]{12,}|npm_[A-Za-z0-9]{20,}|"
                      r"hf_[A-Za-z0-9]{16,}|SG\.[\w-]{10,}\.[\w-]{12,}|"
                      r"(?:sb_(?:secret|publishable)_|supabase_(?:secret|anon)_|pypi-|"
                      r"sk_(?:proj|ant)_|dop_v1_|dapi|gsk_|re_[A-Za-z0-9]+_|whsec_)[\w-]{8,})")
BEARER = re.compile(r"(?i)\b(?:bearer|basic)[ \t]+([A-Za-z0-9._+/=-]{6,})")
AUTH_FIELD = re.compile(r"""authorization[\s:'",=]*$""", re.I)
PROSE_BEFORE = re.compile(r"[a-zA-Z][ \t]+$")
PROSE_AFTER = re.compile(r"[ \t]+[a-zA-Z]")
PEM_START = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
ATOM = re.compile(r"[A-Za-z0-9_+/=-]{16,}")
HASH = re.compile(r"(?:[\da-fA-F]{32}|[\da-fA-F]{40}|[\da-fA-F]{64}|[\da-fA-F]{96}|[\da-fA-F]{128}|"
                  r"sha(?:1|256|384|512)-[A-Za-z0-9+/]+=*)\Z")
ESCAPE = re.compile(r"\\(?:x([\da-fA-F]{2})|u([\da-fA-F]{4})|([\x22\x27\\/]))")


def recognized(value):
    # PEM delimiters are handled with a forward cursor in the raw view.
    return (PROVIDER.search(value) is not None or PEM_START.search(value) is not None or
            any(shape.search(value) for shape in SHAPES[1:]))


def decoded_key(value):
    if "%" in value and recognized(unquote(value)):
        return True
    if "\\" in value:
        unescaped = ESCAPE.sub(lambda m: m[3] or chr(int(m[1] or m[2], 16)), value)
        if recognized(unescaped):
            return True
    if len(value) < 16 or len(value) > 16384:
        return False
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        return False
    return recognized(decoded.decode("ascii", errors="replace"))


def opaque(value):
    return decoded_key(value) or opaque_text(value)


def mask_source(text, path=""):
    return mask_source_with_lines(text,path)[0]


def mask_source_with_lines(text, path=""):
    """Return masked text and the source-line numbers where a possible credential was detected."""
    path = os.fsdecode(path).lower()
    lockfile = os.path.basename(path).endswith((".lock", "lock.json", "lock.yaml"))
    spans = []
    local_spans = []

    def hide(start, end, *, repeat=True):
        if end > start:
            (spans if repeat else local_spans).append((start, end))

    def suspicious(value):
        return recognized(value) or opaque(value)

    def assembled(pieces, word_parts=None):
        value = "".join(pieces)
        if recognized(value) or decoded_key(value):
            return True
        if spelled_words(pieces if word_parts is None else word_parts):
            return False
        return opaque_text(value) or opaque_join(pieces)

    # All rules inspect the same original complete file. No intermediate string leaves this function.
    at = 0
    while True:
        found = PEM_START.search(text, at)
        if not found:
            break
        closing = PEM_END.search(text, found.end())
        at = closing.end() if closing else len(text)
        hide(found.start(), at)
    extension = re.compile(r"[a-zA-Z0-9_-]*")
    for shape in SHAPES[1:] + (PROVIDER,):
        for match in shape.finditer(text):
            hide(match.start(), extension.match(text, match.end()).end())
    for match in BEARER.finditer(text):
        before = text[max(0, match.start()-64):match.start()]
        after = text[match.end():match.end()+64]
        header = AUTH_FIELD.search(before)
        basic = match[0][:5].lower() == "basic"
        prose_word = match[1].rstrip(".")
        if (not basic and not header and prose_word.isalpha()
                and (prose_word.islower() or prose_word.istitle() or prose_word.isupper())
                and (PROSE_BEFORE.search(before) or PROSE_AFTER.match(after))
                and wordlike(prose_word) and not suspicious(prose_word)):
            continue
        if basic and not header:
            # In ordinary prose "basic" frequently precedes a noun. A Basic auth
            # credential carries a base64-encoded user:password combination.
            try:
                pair = base64.b64decode(match[1]+"="*(-len(match[1])%4),validate=True)
            except (ValueError,binascii.Error):
                pair = b""
            if b":" not in pair and not suspicious(match[1]):
                continue
        hide(*match.span(1))
    tokens, comments = bindings(text, path, suspicious, assembled, hide)
    addresses(text,opaque,hide)
    calls_and_comparisons(tokens,recognized,hide,opaque)
    opaque_contexts(text,path,tokens,comments,opaque,hide)
    field_name = field_classifier(path)
    direct_values(text, hide, {t.end for t in tokens if t.quote}, field_name)
    config_values(text, path, hide, comments)
    markup_values(text, hide, tokens, field_name, path.endswith((".jsx", ".tsx", ".js", ".mjs", ".cjs", ".ts")))
    sql_values(text, tokens, hide)

    # Check random-looking quoted values (also comments/standalone encoded words), preserving
    # specific public formats. Raw provider matches still win inside every exempt context.
    public = public_literals(tokens, path, suspicious)
    public = {span for span in public if not recognized(text[span[0]:span[1]]) and not decoded_key(text[span[0]:span[1]])}
    covered = sorted(a for a,_ in chain(spans, local_spans))
    for token in tokens:
        if not token.quote or (token.start,token.end) in public:
            continue
        value = token.value
        if decoded_key(value):
            hide(token.start, token.end)
        elif (bisect_right(covered,token.end-1) == bisect_right(covered,token.start-1)
              and opaque(value) and not (lockfile and HASH.fullmatch(value))):
            if not re.search(r"/[\w.-]+\.[a-zA-Z]+$", value):
                hide(token.start, token.end)
    for match in ATOM.finditer(text):
        value = match.group()
        prefix = text[max(0, match.start() - 8):match.start()].rstrip()
        comment = prefix.endswith(("#", "//", "/*", "--"))
        if decoded_key(value) or (comment and opaque(value)):
            hide(*match.span())
    if not spans and not local_spans:
        return text, ()
    protected = set(permission_literals(text)) if path.endswith((".yaml",".yml")) else set()
    code_names = path.endswith((".js", ".jsx", ".ts", ".tsx", ".py", ".rb", ".go", ".cs", ".java",
                                ".kt", ".swift", ".rs", ".php", ".c", ".cpp", ".h", ".sql"))
    names = set()
    for i, token in enumerate(tokens):
        if token.quote or not token.value.isidentifier():
            continue
        prev = tokens[i-1].value if i else ""
        nxt = tokens[i+1].value if i+1 < len(tokens) else ""
        if (prev in (".","->","class","def","function","type","struct","const","let","var")
                or nxt in ("=",":=","(") or nxt == ":" and prev in ("{",",")):
            names.add(token.value)
    for i,t in enumerate(tokens):
        if code_names and not t.quote and t.value in names:
            protected.add((t.start,t.end))
        if not t.quote or i+1 >= len(tokens):
            continue
        prev = tokens[i-1].value if i else ""
        following = tokens[i+1].value
        if (following in (":","=>") and prev in ("{",",") or following == "]" and prev == "["
                and i >= 2 and tokens[i-2].value.isidentifier()):
            if not suspicious(t.value):
                protected.add((t.start,t.end))
    guard = sorted(protected | public)
    def is_value(span):
        pos = bisect_right(guard,(span[0],len(text)+1))-1
        return pos < 0 or guard[pos][1] < span[1]
    spans = [span for span in spans if is_value(span)]
    values = {text[a:b] for a,b in spans if 4 <= b-a <= 4096}
    # A join can hide a separator locally without hiding every use of it.
    spans.extend(span for span in local_spans if is_value(span))
    if not spans:
        return text, ()
    # Index exact values once. A second occurrence qualifies only in another literal or
    # as a complete comment word. An identifier sharing part of a value always survives.
    newlines = [m.end() for m in re.finditer(r"\r\n|\r|\n", text)]
    key_lines = {bisect_right(newlines, start)+1 for start, _ in spans}
    repeated_config(text,path,values,hide)
    for t in tokens:
        if t.quote and t.value in values and is_value((t.start,t.end)):
            hide(t.start,t.end)
    for start,end in comments:
        for word in re.finditer(r"[\w./+-]+",text[start:end]):
            if word[0] in values and (suspicious(word[0]) or
                    short_fragment(word[0])):
                hide(start+word.start(),start+word.end())
    merged = []
    for start, end in sorted(spans):
        if not is_value((start,end)):
            continue
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out, at = [], 0
    for start, end in merged:
        out.extend((text[at:start], re.sub(r"[^\r\n]+", HIDDEN, text[start:end])))
        at = end
    out.append(text[at:])
    return "".join(out),tuple(sorted(key_lines))
