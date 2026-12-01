"""Recognize direct literal fields and syntactically joined object members."""
import re
from string import ascii_letters, ascii_lowercase, ascii_uppercase


IDENT = re.compile(r"[A-Za-z_$][\w$]*$")
ALNUM = re.compile(r"[^\W_]")
ESCAPE = re.compile(r"\\(?:u\{[0-9a-fA-F]{1,6}(?: [0-9a-fA-F]{1,6})*\}|"
                    r"N\{[A-Z0-9 -]+\}|U[0-9a-fA-F]{8}|u[0-9a-fA-F]{4}|"
                    r"x[0-9a-fA-F]{2}|[0-7]{1,3}|\r\n|[\s\S])")
ALPHABETS = tuple(frozenset(alphabet) for alphabet in (ascii_lowercase, ascii_uppercase, ascii_letters))


def is_separator(value):
    """Recognize a piece made of punctuation, whitespace or written escapes."""
    if not ALNUM.search(value):
        return True
    return "\\" in value and not ALNUM.search(ESCAPE.sub("", value))


def joined_literals(parts, suspicious, assembled, *, check_whole=True):
    pieces = [part.value for part in parts]
    if check_whole and suspicious("".join(pieces)):
        return True
    values = [piece for piece in pieces if not is_separator(piece)]
    # Word- and character-table literals need stronger evidence than a long
    # run of letters produced by joining many independent single characters.
    return len(values) > 1 and all(len(value) >= 4 for value in values) and assembled(values)


def field_literals(tokens, sensitive, suspicious, assembled, separator_binding, hide, work_limit, complexity_error):
    """A flat field belongs only to its enclosing object. Nested mappings have separate frames."""
    stack = []
    members = {}
    for i, token in enumerate(tokens):
        v = token.value
        if token.quote:
            if (v.startswith("--") and sensitive(v[2:]) and i and tokens[i-1].value in ("[", ",")
                    and i+2 < len(tokens) and tokens[i+1].value == "," and tokens[i+2].quote):
                hide(tokens[i+2].start, tokens[i+2].end)
            continue
        if v == "{":
            owner = tokens[i-2].value if i >= 2 and tokens[i-1].value == "=" else None
            stack.append((owner, {}))
        elif v == "}" and stack:
            owner, fields = stack.pop()
            name, value = fields.get("name"), fields.get("value")
            if name and value and sensitive(name.value):
                hide(value.start, value.end)
            if owner and IDENT.fullmatch(owner):
                for field, literal in fields.items():
                    members[owner, field] = literal
        elif v == ":" and stack and i and i+1 < len(tokens) and tokens[i+1].quote:
            field = tokens[i-1].value
            if len(field) <= 256:
                stack[-1][1][field] = tokens[i+1]
        elif v == "=>" and i and sensitive(tokens[i-1].value) and i+1 < len(tokens) and tokens[i+1].quote:
            hide(tokens[i+1].start,tokens[i+1].end)
    if not members:
        return
    work = 0
    i = 0
    while i+2 < len(tokens):
        parts = []
        while i < len(tokens):
            token = tokens[i]
            if parts and token.quote and is_separator(token.value):
                part = token
                i += 1
            elif i+2 < len(tokens) and tokens[i+1].value == ".":
                part = members.get((token.value, tokens[i+2].value))
                if not part:
                    break
                i += 3
            elif parts and not token.quote:
                part = separator_binding(token.value)
                if not part:
                    break
                i += 1
            else:
                break
            parts.append(part)
            if i >= len(tokens) or tokens[i].quote or tokens[i].value != "+":
                break
            i += 1
        if len(parts) > 1:
            work += sum(len(part.value) for part in parts)
            if work > work_limit:
                raise ValueError(complexity_error)
            if joined_literals(parts, suspicious, assembled):
                for part in parts:
                    hide(part.start, part.end, repeat=not is_separator(part.value))
        if not parts:
            i += 1


def adjacent_strings(tokens, suspicious, assembled, hide):
    """Recognize adjacent Python literals, including newlines inside parentheses."""
    i = 0
    while i < len(tokens)-1:
        parenthesized = not tokens[i].quote and tokens[i].value == "("
        if not parenthesized and not tokens[i].quote:
            i += 1
            continue
        i += int(parenthesized)
        literals = []
        while i < len(tokens):
            token = tokens[i]
            if token.quote:
                literals.append(token)
            elif not parenthesized or token.value not in ("\r\n", "\n", "\r"):
                break
            i += 1
        if len(literals) > 1:
            # A complete alphabet written out as individual letters is public
            # table data, even when reordered. Keep inspecting named keys elsewhere.
            if len(literals) in (26, 52) and frozenset(t.value for t in literals) in ALPHABETS:
                continue
            whole_group = parenthesized and i < len(tokens) and tokens[i].value == ")"
            if joined_literals(literals, suspicious, assembled, check_whole=whole_group):
                for token in literals:
                    hide(token.start, token.end, repeat=not is_separator(token.value))
