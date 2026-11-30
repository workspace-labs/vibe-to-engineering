"""Source syntax where the sensitive field and its literal need not be adjacent."""
import re

from source_mask_expr import TOO_COMPLEX, sensitive

YAML = re.compile(r"""(?m)^([ \t]*)(?:-[ \t]+)?["']?([\w.-]+)["']?[ \t]*:[ \t]*([^\r\n]*)""")
TAG = re.compile(r"""<([\w:.-]+)\b([^<>]{0,2048})>""")
ATTR = re.compile(r"""\b(name|id|property|value|content)\s*=\s*(["'])(.*?)\2""", re.I | re.S)
SQL_VALUE = re.compile(r"""(?i)\b(?:password|identified\s+by|token|secret)\s+(?:=\s*)?(['"])((?:\\.|(?!\1)[^\\\r\n])*)\1""")
LINE_TAIL = re.compile(r"[^\r\n]*")
SHELL_CONT = re.compile(r"\r?\n[^\s;#]+")
BARE = re.compile(r"""(?im)(?:^|[\s#/*?&;<])([\w.$-]+)\s*(?:=|:)\s*([^\s"'\x60\[\]{}(),;<>]+)""")


def config_values(text, path, hide):
    # Unquoted scalar data and comments have no language-level identifier lookup.
    config = path.endswith((".yaml", ".yml", ".ini", ".cfg", ".conf", ".properties", ".sh", ".zsh", ".bash"))
    prose = path.endswith((".txt", ".md", ".rst"))
    covered_to = 0
    for found in BARE.finditer(text):
        if found.start(2) < covered_to:
            continue
        name, value = found.groups()
        if not sensitive(name) or value.startswith(("$", "process.env.", "os.environ", "ENV.")):
            continue
        if value.lower() in ("bearer", "basic") and name.lower() == "authorization":
            continue
        nearby = text[max(0, found.start() - 6):found.start(1)].lstrip()
        in_comment = nearby.rstrip().endswith(("#", "/*", "//", "*", "--"))
        if (config or prose or in_comment or value.isdigit()) and not nearby.endswith(("&", "?")):
            start, end = found.span(2)
            if prose:
                end = LINE_TAIL.match(text, end).end()
            if config:
                while end and text[end-1] == "\\":
                    cont = SHELL_CONT.match(text, end)
                    if not cont:
                        break
                    end = cont.end()
            hide(start, end)
            covered_to = end
    if not path.endswith((".yaml", ".yml")):
        return
    lines = text.splitlines(keepends=True)
    offset = 0
    parent = None
    for line in lines:
        indent = len(line) - len(line.lstrip(" \t"))
        stripped = line.strip()
        if parent is not None and stripped:
            if indent > parent:
                hide(offset + indent, offset + len(line.rstrip("\r\n")))
            else:
                parent = None
        found = YAML.match(line)
        if found and sensitive(found[2]):
            value = found[3].strip()
            if not value or value[0] in "|>" or value.startswith("#"):
                parent = indent
            elif value[0] not in "'\"":
                parent = indent
                hide(offset + found.start(3), offset + found.end(3))
        offset += len(line)


def markup_values(text, hide):
    for tag in TAG.finditer(text):
        name, attrs = tag.groups()
        fields = list(ATTR.finditer(attrs))
        named = any(m[1].lower() in ("name", "id", "property") and sensitive(m[3]) for m in fields)
        if named:
            for field in fields:
                if field[1].lower() in ("content", "value"):
                    hide(tag.start(2) + field.start(3), tag.start(2) + field.end(3))
        if sensitive(name) or (named and name.lower() in ("string", "property", "entry")):
            if text.startswith("<![CDATA[", tag.end()):
                start = tag.end() + 9
                end = text.find("]]>", start)
            else:
                start = tag.end()
                end = text.find("<", start)
            hide(start, end if end >= 0 else len(text))


def sql_values(text, tokens, hide):
    """SQL password clauses and positional values in INSERT with an explicit column list."""
    for match in SQL_VALUE.finditer(text):
        start, end = match.span(2)
        quote = match[1]
        if text.startswith(quote * 3, start - 1):
            continue  # triple-quoted source literal is handled by direct_values
        while text.startswith(quote * 2, end):
            close = text.find(quote, end + 2)
            end = close if close >= 0 else len(text)
        hide(start, end)
    i = 0
    while i < len(tokens):
        word = tokens[i]
        i += 1
        if word.quote or word.value.lower() not in ("into", "replace", "insert"):
            continue
        # Schema and table names can be quoted and dotted. Whitespace newlines are tokens.
        columns = i
        while columns < min(i + 12, len(tokens)) and tokens[columns].value != "(":
            columns += 1
        if columns >= len(tokens) or tokens[columns].value != "(":
            continue
        end = columns + 1
        protected = set()
        index = 0
        while end < len(tokens) and tokens[end].value != ")":
            token = tokens[end]
            if token.value == ",":
                index += 1
            elif sensitive(token.value):
                protected.add(index)
            elif not (token.quote or token.value.isidentifier() or token.value.isspace()):
                break
            end += 1
        if end >= len(tokens) or tokens[end].value != ")":
            continue
        i = end + 1
        if not protected:
            continue
        while i < len(tokens) and tokens[i].value.isspace():
            i += 1
        if i >= len(tokens) or tokens[i].value.lower() != "values":
            continue
        i += 1
        depth, field = 0, 0
        while i < len(tokens):
            token = tokens[i]
            if token.quote:
                if depth and field in protected:
                    hide(token.start, token.end)
            elif token.value == "(":
                depth += 1
            elif token.value == ")" and depth:
                depth -= 1
            elif token.value == "," and depth <= 1:
                field = field + 1 if depth else 0
            elif not depth and not token.value.isspace():
                break
            elif depth and field in protected and token.value.isdigit():
                hide(token.start, token.end)
            i += 1


DIRECT = re.compile(r"""(?<![\w.$-])([A-Za-z_$][\w.$-]*)["']?[ \t]*(?:=|:)[ \t]*(?:\$|[rRuUbBfF]{1,2})?(""" +
                    "'''|\"\"\"" + r"""|['"`])""")
QUERY_FIELD = re.compile(r"""[?&#]([\w.-]+)=([^&;#\s"'\x60<>]*)""")


def direct_values(text, hide):
    """Find an assignment even inside prose or comments whose apostrophes aren't source quotes."""
    work = 0
    for field in DIRECT.finditer(text):
        if not sensitive(field[1]):
            continue
        quote = field[2]
        start = pos = field.end()
        while pos < len(text):
            if text.startswith(quote, pos):
                break
            if text[pos] == "\\":
                pos += 1
            pos += 1
        work += pos - start
        if work > max(len(text) * 3, 4096):
            raise ValueError(TOO_COMPLEX)
        hide(start, min(pos, len(text)))
    for field in QUERY_FIELD.finditer(text):
        if sensitive(field[1]):
            hide(*field.span(2))
