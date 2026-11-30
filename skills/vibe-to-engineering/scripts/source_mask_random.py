"""Distinguish opaque data from readable identifiers, paths and structured literals."""
from collections import Counter
import math
import re

# Credential alphabets can occur within a MIME type or a human-readable prefix.
CHUNK = re.compile(r"[A-Za-z0-9_+/=-]{16,}")
RUN = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
ALNUM = re.compile(r"[a-zA-Z0-9]{16,}")
VOWEL = re.compile("[aeiouy]", re.I)
CONSONANTS = re.compile(r"[bcdfghjklmnpqrstvwxz]{5}", re.I)
HEX = re.compile(r"[a-fA-F0-9]{24,}$")
UUID = re.compile(r"[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}\Z")
UNLIKELY = re.compile(r"q(?!u)|[jqxz][bcdfgjkmpqvwxz]|[bcdfgjkmpqvwxz][qxz]", re.I)


def wordlike(part):
    if part.isdigit():
        return len(part) <= 4
    if len(part) < 4:
        return False
    return (VOWEL.search(part) is not None and not CONSONANTS.search(part)
            and not UNLIKELY.search(part))


def word_runs(value):
    """Recognize compound labels such as requestHTML or Item3DViewer."""
    runs = RUN.findall(value)
    has_word = any(wordlike(run) and run.isalpha() and
                   any(run[i:i+2].lower() in COMMON_PAIRS for i in range(len(run)-1))
                   for run in runs)
    return has_word and all(wordlike(run) or run.isupper() or run.isdigit() or
                            2 <= len(run) <= 3 and VOWEL.search(run) for run in runs)


def spelled_words(pieces):
    """Keep literal word boundaries when a program concatenates human labels."""
    def readable(p):
        if p.isalpha() and (p.islower() or p.istitle() or p.isupper()):
            return len(p) <= 3 or len(p) <= 16 and wordlike(p)
        return p.isascii() and p.isalnum() and len(p) <= 32 and word_runs(p)

    return len(pieces) > 1 and all(readable(p) for p in pieces if p and p != "-")


def opaque_join(pieces):
    """A short join has spelling evidence at each literal boundary, even without digits."""
    fragments = [p for p in pieces if p and p != "-"]
    if len(fragments) < 2 or sum(map(len, fragments)) < 16:
        return False
    if not all(p.isascii() and p.isalnum() and 4 <= len(p) <= 32 for p in fragments):
        return False
    for part in fragments:
        word = re.sub(r"[vV]?[0-9]+$", "", part)
        if not word or word.isalpha() and (word.islower() or word.istitle() or word.isupper()):
            continue
        # A readable identifier can mix an ordinary word with acronyms, a version or an axis.
        if word_runs(word):
            continue
        return True
    return False


def short_fragment(value):
    """An exact, previously marked short credential can recur in a comment."""
    return (4 <= len(value) <= 15 and value.isalnum() and not value.isupper()
            and not value.islower() and any(c.isdigit() for c in value)
            and not any(wordlike(p) for p in RUN.findall(value) if p.isalpha()))


def noisy(chunk):
    size = len(chunk)
    if size < 16 or UUID.fullmatch(chunk):
        return False
    # Embedded slash and plus are also separators in unquoted shell/Make data.
    if "/" in chunk and "+" in chunk and opaque_join(re.split(r"[+/]", chunk)):
        return True
    if HEX.fullmatch(chunk):
        return True
    counts = Counter(chunk)
    entropy = sum(-n/size * math.log2(n/size) for n in counts.values())
    mixed = sum((any(c.isupper() for c in counts), any(c.islower() for c in counts),
                 any(c.isdigit() for c in counts), not chunk.isalnum()))
    parts = RUN.findall(chunk)
    if size >= 24 and chunk.isalpha() and entropy >= 3.0:
        # Small samples from a letters-only generator can have modest Shannon
        # entropy. Use spelling as a second signal, including for mixed-case text.
        lower = chunk.lower()
        familiar = sum(lower[i:i+2] in COMMON_PAIRS for i in range(size-1))
        if len(parts) == 1 and familiar < size * 0.45:
            return True
        if len(parts) >= 4 and familiar < size / 4:
            return True
    if size >= 24 and not chunk.isalnum() and entropy >= 3.0:
        # A delimiter does not turn adjacent long random runs into readable words.
        segments = [s.lower() for s in re.findall(r"[A-Za-z]+",chunk) if len(s) >= 8]
        long_size = sum(map(len,segments))
        if long_size >= 24:
            familiar = sum(s[i:i+2] in COMMON_PAIRS for s in segments for i in range(len(s)-1))
            if familiar < long_size / 3:
                return True
    if any(len(p) >= 8 and not wordlike(p) and (CONSONANTS.search(p) or UNLIKELY.search(p))
           for p in parts) and size >= 24 and entropy >= 3.0:
        return True
    if not (mixed >= 3 and entropy >= 3.3 or size >= 24 and entropy >= 3.65):
        return False
    if len(parts) >= 6 and len(parts) > size / 4 and chunk.isalnum():
        # Ordinary camel-case words may start with a capital. Random data repeatedly
        # flips case or jumps between isolated digits and tiny letter fragments.
        abrupt = sum(len(p) <= 2 or p.isupper() and len(p) >= 3 for p in parts)
        if abrupt >= 3 and abrupt * 2 >= len(parts):
            return True
    letters = sum(len(p) for p in parts if not p.isdigit())
    if not letters:
        return False
    words = sum(len(p) for p in parts if p.isalpha() and wordlike(p))
    if words > letters * 0.65:
        if len(parts) == 1 and size >= 20:
            # A long lowercase random string can have vowels yet few common letter pairs.
            lower = chunk.lower()
            familiar = sum(lower[i:i+2] in COMMON_PAIRS for i in range(size-1))
            return familiar < size / 3
        return False
    # Short conventional tags can be separated by punctuation. A series of abrupt
    # case changes *inside* a word is characteristic of randomly generated text.
    grouped = re.findall(r"[A-Za-z]+",chunk)
    if not grouped:
        return False
    orderly = all(s.islower() or s.isupper() or s.istitle() for s in grouped)
    if orderly and all(len(s) <= 3 or wordlike(s) for s in grouped):
        # Repeated mixed letter+number chunks (such as a generated serial) are opaque.
        return not re.search(r"[-+_/=]",chunk) and len(parts) >= 6 and any(p.isdigit() for p in parts)
    return True


COMMON_PAIRS = frozenset("th he in er an re on at en nd ti es or te of ed is it al ar st to nt ng se ha as ou io le ve co me de hi ri ro ic ne ea ra ce li ch ll be ma si om ur".split())


def opaque_text(value):
    if len(value) < 16 or not value.isascii() or not value.isprintable() or any(c.isspace() for c in value):
        return False
    if UUID.fullmatch(value) or value.startswith(("./","../","data:image/")) or "://" in value:
        return False
    return any(noisy(chunk[0]) or any(noisy(piece[0]) for piece in ALNUM.finditer(chunk[0])
                                      if len(piece[0]) != len(chunk[0])) for chunk in CHUNK.finditer(value))
