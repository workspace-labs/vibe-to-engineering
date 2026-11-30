"""Recognize direct literal fields and syntactically joined object members."""
import re


IDENT = re.compile(r"[A-Za-z_$][\w$]*$")


def field_literals(tokens, sensitive, suspicious, hide, work_limit, complexity_error):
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
        while i+2 < len(tokens) and tokens[i+1].value == ".":
            part = members.get((tokens[i].value, tokens[i+2].value))
            if not part:
                break
            parts.append(part)
            i += 3
            if i >= len(tokens) or tokens[i].value != "+":
                break
            i += 1
        if len(parts) > 1:
            work += sum(len(part.value) for part in parts)
            if work > work_limit:
                raise ValueError(complexity_error)
            if suspicious("".join(part.value for part in parts)):
                for part in parts:
                    hide(part.start, part.end)
        if not parts:
            i += 1


def adjacent_strings(tokens, suspicious, hide):
    """Implicit concatenation in a Python parenthesized string expression."""
    i = 0
    while i < len(tokens)-1:
        if tokens[i].value != "(" or not tokens[i+1].quote:
            i += 1
            continue
        start = i + 1
        i = start
        while i < len(tokens) and tokens[i].quote:
            i += 1
        if i-start > 1 and i < len(tokens) and tokens[i].value == ")":
            literals = tokens[start:i]
            if suspicious("".join(t.value for t in literals)):
                for t in literals:
                    hide(t.start,t.end)
