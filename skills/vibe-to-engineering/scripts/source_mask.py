"""Mask a complete decoded file before selecting ranges or searching. No I/O and no evaluation."""
import base64
import binascii
import math
import os
import re
from collections import Counter
from urllib.parse import unquote

from source_mask_expr import TOO_COMPLEX, bindings
from source_mask_formats import config_values, direct_values, markup_values, sql_values
from source_mask_shapes import SHAPES

HIDDEN = "<hidden value>"
PROVIDER = re.compile(r"\b(?:ASIA[A-Z0-9]{16}|glpat-[\w-]{12,}|npm_[A-Za-z0-9]{20,}|"
                      r"hf_[A-Za-z0-9]{16,}|SG\.[\w-]{10,}\.[\w-]{12,}|"
                      r"(?:sb_(?:secret|publishable)_|supabase_(?:secret|anon)_|pypi-|"
                      r"sk_(?:proj|ant)_|dop_v1_|dapi|gsk_|re_[A-Za-z0-9]+_|whsec_)[\w-]{8,})")
BEARER = re.compile(r"(?i)\b(?:bearer|basic)[ \t]+([A-Za-z0-9._+/=-]{6,})")
URL_PASSWORD = re.compile(r"""(?<![a-zA-Z0-9+.-])[a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s"'<>]*:([^/@\s"'<>]+)@""")
PEM_START = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
ATOM = re.compile(r"[A-Za-z0-9_+/=-]{16,}")
UUID = re.compile(r"[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}\Z")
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


# Conventional public identifiers combine short words with punctuation and use a
# consistent case. Digit-bearing and mixed-case opaque chunks never enter this exception.
WORD_LABEL = re.compile(r"(?:[A-Za-z]{2,16}[./_+\-]){1,12}[A-Za-z]{2,16}\Z")
WORD = re.compile(r"[A-Za-z]+")
VOWEL = re.compile("[aeiouy]", re.I)


def word_label(value):
    if not WORD_LABEL.fullmatch(value):
        return False
    words = WORD.findall(value)
    casing = value.islower() or value.isupper() or all(word.istitle() for word in words)
    return casing and all(len(word) <= 3 or VOWEL.search(word) for word in words)


def opaque(value):
    if not 16 <= len(value) or UUID.fullmatch(value):
        return False
    if decoded_key(value):
        return True
    if (word_label(value) or not value.isascii() or not value.isprintable() or any(ch.isspace() for ch in value)
            or value.startswith(("/", "./", "../", "data:image/"))
            or "://" in value):
        return False
    counts = Counter(value)
    entropy = sum(-n / len(value) * math.log2(n / len(value)) for n in counts.values())
    mixed = sum(bool(rule.search(value)) for rule in MIXED)
    return (entropy >= 3.3 and mixed >= 3 or len(value) >= 24 and entropy >= 3.65
            or len(value) >= 24 and re.fullmatch(r"[a-fA-F\d]+", value) is not None)


MIXED = tuple(re.compile(kind) for kind in ("[A-Z]", "[a-z]", "[0-9]", "[^a-zA-Z0-9]"))


def mask_source(text, path=""):
    """Return display text. Mark every covered physical line, retaining its original terminator."""
    path = os.fsdecode(path).lower()
    lockfile = os.path.basename(path).endswith((".lock", "lock.json", "lock.yaml"))
    spans = []

    def hide(start, end):
        if end > start:
            spans.append((start, end))

    def suspicious(value):
        return recognized(value) or opaque(value) or decoded_key(value)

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
    for pattern in (URL_PASSWORD, BEARER):
        for match in pattern.finditer(text):
            hide(*match.span(1))
    direct_values(text, hide)
    config_values(text, path, hide)
    markup_values(text, hide)
    tokens = bindings(text, path, suspicious, hide)
    sql_values(text, tokens, hide)

    # Check random-looking quoted values (also comments/standalone encoded words), preserving
    # specific public formats. Raw provider matches still win inside every exempt context.
    for token in tokens:
        if not token.quote:
            continue
        value = token.value
        if decoded_key(value):
            hide(token.start, token.end)
        elif opaque(value) and not (lockfile and HASH.fullmatch(value)):
            if not re.search(r"/[\w.-]+\.[a-zA-Z]+$", value):
                hide(token.start, token.end)
    for match in ATOM.finditer(text):
        value = match.group()
        prefix = text[max(0, match.start() - 8):match.start()].rstrip()
        comment = prefix.endswith(("#", "//", "/*", "--"))
        if decoded_key(value) or (comment and opaque(value)):
            hide(*match.span())
    if not spans:
        return text
    # A comment or another expression can repeat the very same bytes. Reuse exact
    # matched literals across this file. Bound the work before attempting each scan.
    if sum(b - a for a, b in spans) > max(8192, 16 * len(text)):
        raise ValueError(TOO_COMPLEX)
    values = {text[a:b] for a, b in spans if b - a >= 4}
    if len(values) * len(text) > 40000000:
        raise ValueError(TOO_COMPLEX)
    for value in values:
        at = text.find(value)
        while at >= 0:
            spans.append((at, at + len(value)))
            at = text.find(value, at + len(value))
            if len(spans) > 300000:
                raise ValueError(TOO_COMPLEX)
    merged = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out, at = [], 0
    for start, end in merged:
        out.extend((text[at:start], re.sub(r"[^\r\n]+", HIDDEN, text[start:end])))
        at = end
    out.append(text[at:])
    return "".join(out)
