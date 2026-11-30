"""Source syntax where the sensitive field and its literal need not be adjacent."""
from bisect import bisect_right
import re

from source_mask_expr import TOO_COMPLEX, VARIABLE, field_classifier, partners, sensitive, setting_sensitive

YAML = re.compile(r"""(?m)^([ \t]*)(?:-[ \t]+)?["']?([\w.-]+)["']?[ \t]*:[ \t]*([^\r\n]*)""")
TAG = re.compile(r"""<([\w:.-]+)\b([^<>]{0,2048})>""")
ATTR = re.compile(r"""\b(name|id|property|type|key|defaultvalue|value|content)\s*=\s*(?:(["'])(.*?)\2|([^\s"'<>/=]+))""", re.I | re.S)
SQL_VALUE = re.compile(r"""(?i)\b(?:password|identified\s+by|token|secret)\s+(?:=\s*)?(['"])((?:\\.|(?!\1)[^\\\r\n])*)\1""")
LINE_TAIL = re.compile(r"[^\r\n]*")
SHELL_CONT = re.compile(r"\r?\n[^\s;#]+")


def config_values(text, path, hide, comments):
    """Only treat bare words as values in configuration, comments, commands or connection strings."""
    basename = path.rsplit("/", 1)[-1]
    config = (path.endswith((".yaml", ".yml", ".ini", ".cfg", ".conf", ".properties", ".sh", ".bash",
                             ".zsh", ".bat", ".cmd", ".mk", ".env"))
              or "makefile" in basename or "dockerfile" in basename or basename.startswith(".env.")
              or re.match(r"#![^\r\n]{0,192}\b(?:ba|da|z|k)?sh\b", text))
    field_name = field_classifier(path)
    prose = path.endswith((".txt", ".md", ".rst"))
    yaml = path.endswith((".yml",".yaml"))
    ci = {"true","false","null","inherit"}
    index = 0
    for m in ASSIGN.finditer(text):
        name, value = m.groups()
        if value.startswith(("$","process.env.","os.environ","ENV.")):
            continue
        while index < len(comments) and comments[index][1] <= m.start(1):
            index += 1
        in_comment = index < len(comments) and comments[index][0] <= m.start(1) < comments[index][1]
        prefix = text[max(0,m.start(1)-32):m.start(1)]
        is_shell = COMMAND_START.search(prefix)
        if not (field_name(name) or is_shell and setting_sensitive(name)):
            continue
        prose_field = prose and not re.search(r"\b(?:const|var|let|return|export)\s+$",prefix)
        if (not (config or in_comment or prose_field or is_shell) or
                value.lower() in ci or value in ("|", "|-", ">", ">-", "-") or
                value.lower() in ("basic","bearer") and name.lower()=="authorization"):
            continue
        start, end = m.span(2)
        if yaml and not (re.search(r"(?:^|\n)[ \t]*-[ \t]+$", prefix) and "=" in m[0]):
            continue  # below, including lists, pairs and multiline scalar values
        if prose and not in_comment:
            end = LINE_TAIL.match(text,end).end()
        if config:
            while end and text[end-1] == "\\":
                cont = SHELL_CONT.match(text, end)
                if not cont:
                    break
                end = cont.end()
        hide(start, end)
    for m in CLI_VALUE.finditer(text):
        if sensitive(m[1]):
            hide(*m.span(3))
    for m in BASIC_CLI.finditer(text):
        hide(*m.span(1))
    for m in ENV_SPACE.finditer(text):
        if setting_sensitive(m[1]) and not m[3].startswith("$"):
            hide(*m.span(3))
    if yaml:
        for field in FLOW_FIELD.finditer(text):
            if setting_sensitive(field[1]) and not field[2].startswith("$"):
                hide(*field.span(2))
        yaml_values(text, hide)


ASSIGN = re.compile(r"""(?im)(?<![\w.$-])([\w.$-]+)[ \t]*[?:]?[=:][ \t]*([^\s"'\x60\[\]{}(),;<>]+)""")
COMMAND_START = re.compile(r"(?:^|\s)(?:export|set|env|arg)\s+['\"]?$", re.I)
CLI_VALUE = re.compile(r"""(?:^|\s)--([a-z][\w-]*)(?:=|[ \t]+)(["']?)([^\s"';]+)\2""", re.I)
BASIC_CLI = re.compile(r"""(?:^|\s)["']?(?:-u[ \t]*|--user(?:=|[ \t]+))["']?[^:\s"']+:([^'"\s;]+)""")
ENV_SPACE = re.compile(r"""(?im)^[ \t]*(?:ENV|ARG)[ \t]+([\w-]+)[ \t]+(["']?)([^\s"']+)\2""")
FLOW_FIELD = re.compile(r"""[{,][ \t]*["']?([\w.-]+)["']?[ \t]*:[ \t]*([^"'\s,{}]+)""")
YAML_QUOTED = re.compile(r"""(?:"(?:\\.|[^"\\])*"|'(?:''|[^'])*')""")
YAML_COMMENT = re.compile(r"(?<=\s)#")
PAIR = re.compile(r"""(?:-\s*)?name\s*:\s*['"]?([\w.-]+)['"]?\s*$""", re.I)
ITEM = re.compile(r"[-]\s+(.+)$")


def yaml_values(text, hide):
    offset, parent, pair_column, previous_value = 0, None, None, None
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        bare = body.lstrip(" \t")
        indent = len(body) - len(bare)
        value = None
        item = ITEM.fullmatch(bare)
        field = YAML.match(body)
        if parent is not None and bare and not bare.startswith("#"):
            if (item and indent >= parent) or (indent > parent and not field):
                value = item[1] if item else bare
            else:
                parent = None
        if field:
            name, rhs = field[2], field[3].strip()
            value_start = field.start(3) + len(field[3]) - len(field[3].lstrip())
            if "#" in rhs:
                quoted = YAML_QUOTED.match(rhs)
                comment = YAML_COMMENT.search(rhs, quoted.end() if quoted else 0)
                if comment:
                    rhs = rhs[:comment.start()].rstrip()
            # A key holding a mapping of settings supplies no scalar by itself.
            column = field.start(2)
            if setting_sensitive(name) or name == "value" and not item and pair_column == column:
                if not rhs or rhs[0] in "|>" or rhs.startswith("#"):
                    parent = indent
                elif rhs.lower() not in ("true","false","inherit","null") and not rhs.startswith("$"):
                    value = rhs
                    parent = indent if rhs[0] not in "'\"" else None
            paired = PAIR.fullmatch(bare.split("#", 1)[0].rstrip())
            if paired and setting_sensitive(paired[1]) and previous_value and not item and previous_value[0] == column:
                hide(previous_value[1], previous_value[2])
            previous_value = None
            if name == "value" and rhs and not rhs.startswith("$"):
                start = offset + value_start
                q = int(len(rhs) > 1 and rhs[0] in "'\"" and rhs[-1] == rhs[0])
                previous_value = (column, start+q, start+len(rhs)-q)
            pair_column = column if paired and setting_sensitive(paired[1]) else None
        if value and not value.startswith("$"):
            start = offset + (value_start if field else body.find(value, indent))
            if len(value)>=2 and value[0] in "'\"" and value[-1]==value[0]:
                hide(start+1,start+len(value)-1)
            else:
                hide(start,start+len(value))
        offset += len(line)


PLIST = re.compile(r"<key>\s*([^<>]{1,200}?)\s*</key>\s*<string>([^<>]*)</string>",re.I)


def markup_values(text, hide, tokens, field_name, jsx):
    # An embedded markup fragment ends with its enclosing source literal.
    literals = [(t.start, t.end) for t in tokens if t.quote]
    brace_ends = None
    for comment in re.finditer(r"<!--.*?(?:-->|$)", text, re.S):
        for field in ASSIGN.finditer(text, comment.start(), comment.end()):
            if field_name(field[1]):
                hide(*field.span(2))
    for pair in PLIST.finditer(text):
        if field_name(pair[1]):
            hide(*pair.span(2))
    for tag in TAG.finditer(text):
        name, attrs = tag.groups()
        fields = list(ATTR.finditer(attrs))
        named = any(m[1].lower() in ("name", "id", "property", "type", "key") and field_name(m[3] or m[4] or "") for m in fields)
        if named:
            for field in fields:
                if field[1].lower() in ("content", "value", "defaultvalue"):
                    group = 3 if field[2] else 4
                    start = tag.start(2) + field.start(group)
                    end = tag.start(2) + field.end(group)
                    if jsx and group == 4 and text[start] == "{":
                        if brace_ends is None:
                            brace_ends = {tokens[i].start: tokens[j].end for i,j in partners(tokens).items()
                                          if tokens[i].value == "{"}
                        # Only literal tokens in the expression carry text. A brace inside a string
                        # is part of its token and cannot terminate the containing JSX expression.
                        end = min(brace_ends.get(start, end), tag.end())
                        index = bisect_right(literals, (start, len(text)+1))
                        while index < len(literals) and literals[index][1] <= end:
                            hide(*literals[index])
                            index += 1
                    else:
                        hide(start, end)
        if field_name(name) or (named and name.lower() in ("string", "property", "entry")):
            if text.startswith("<![CDATA[", tag.end()):
                start = tag.end() + 9
                end = text.find("]]>", start)
            else:
                start = tag.end()
                end = text.find("<", start)
            stop = end if end >= 0 else len(text)
            index = bisect_right(literals, (tag.start(),len(text)+1))-1
            if index >= 0 and literals[index][1] >= tag.end():
                stop = min(stop,literals[index][1])
            hide(start,stop)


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


def direct_values(text, hide, closing_quotes, field_name):
    """Find an assignment even inside prose or comments whose apostrophes aren't source quotes."""
    work = 0
    for field in DIRECT.finditer(text):
        if not field_name(field[1]) or field.start(2) in closing_quotes:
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
        if not VARIABLE.fullmatch(text[start:pos]):
            hide(start, min(pos, len(text)))
    for field in QUERY_FIELD.finditer(text):
        if field_name(field[1]):
            hide(*field.span(2))


def permission_literals(text):
    """Locations of fixed grant vocabulary under a YAML permissions mapping."""
    spans = []
    parent = None
    pos = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        bare = body.lstrip()
        indent = len(body)-len(bare)
        if bare and parent is not None and indent <= parent:
            parent = None
        m = YAML.match(body)
        if m and (parent is not None or m[2] == "permissions"):
            if m[2] == "permissions":
                parent = indent
            for word in re.finditer(r"""(?<=:)[ \t]*["']?(read|write|none|read-all|write-all)\b""",body,re.I):
                spans.append((pos+word.start(1),pos+word.end(1)))
        pos += len(line)
    return spans


def repeated_config(text,path,values,hide):
    """Index complete scalar values once, excluding keys and partial words."""
    if not path.endswith((".yaml",".yml",".cfg",".conf",".ini",".properties",".toml",".mk")):
        return
    offset = 0
    for line in text.splitlines(keepends=True):
        m = SCALAR.match(line)
        if m and m[1] in values:
            hide(offset+m.start(1),offset+m.end(1))
        offset += len(line)


SCALAR = re.compile(r"""[ \t]*(?:(?:[-][ \t]+)?[\w.-]+[ \t]*[:=][ \t]*|[-][ \t]+)([^"'#;\s][^#;\r\n]*?)[ \t]*(?:[#;]|$)""")
