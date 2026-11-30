"""Literal values in call, comparison, command and address contexts."""
import re

from source_mask_expr import field_classifier, partners, sensitive
from source_mask_formats import ENV_SPACE


CALL_KEY = {"setheader", "addheader", "setitem", "set", "put", "append", "insert", "add",
            "set_config", "setattribute", "add_header", "set_header", "set_item", "setvalue"}
COMPARE = {"==", "===", "!=", "!=="}


def calls_and_comparisons(tokens, recognized, hide, opaque):
    # Whitespace tokens carry line information for other rules. Here only syntax matters.
    tokens = [t for t in tokens if t.quote or not t.value.isspace()]
    pairs = partners(tokens)
    switches = []

    def comparison(name, literal):
        if not literal.quote or not sensitive(name):
            return
        plain = name.lower().strip("$")
        if plain in ("token", "authorization") and not (recognized(literal.value) or opaque(literal.value)):
            return
        hide(literal.start,literal.end)

    for i,t in enumerate(tokens):
        v = t.value
        while switches and i >= switches[-1][0]:
            switches.pop()
        if i+1 >= len(tokens):
            continue
        if v.lower() in ("switch","when") and tokens[i+1].value == "(":
            close = pairs.get(i+1)
            if close and close+1 in pairs and tokens[close+1].value == "{":
                switches.append((pairs[close+1],tokens[close-1].value))
        if switches and v.lower() == "case":
            comparison(switches[-1][1],tokens[i+1])
        elif switches and t.quote and tokens[i+1].value == "->":
            comparison(switches[-1][1],t)
        if i and v in COMPARE:
            if tokens[i+1].quote:
                comparison(tokens[i-1].value,tokens[i+1])
            elif tokens[i-1].quote:
                j = i+1
                while j+2 < len(tokens) and tokens[j+1].value in (".","->"):
                    j += 2
                comparison(tokens[j].value,tokens[i-1])
        if i >= 2 and i+2 < len(tokens) and v.lower() == "equals" and tokens[i-1].value == "." and tokens[i+1].value == "(":
            comparison(tokens[i-2].value,tokens[i+2])
        if tokens[i+1].value.lower() == "to" and sensitive(v) and i+2 < len(tokens) and tokens[i+2].quote:
            hide(tokens[i+2].start,tokens[i+2].end)
        if tokens[i+1].value != "(" or i+1 not in pairs:
            continue
        end = pairs[i+1]
        first = i+2
        while first < end and tokens[first].value.isspace():
            first += 1
        if first >= end:
            continue
        arg = tokens[first]
        if v.lower() == "fromcharcode" and end-first < 512:
            args = [x for x in tokens[first:end] if x.value != "," and not x.value.isspace()]
            if [x.value for x in args[:4]] == [".", ".", ".", "["] and args[-1].value == "]":
                args = args[4:-1]
            if args and all(not x.quote and BYTE_NUMBER.fullmatch(x.value) for x in args):
                built = "".join(chr(int(x.value, 16 if x.value.lower().startswith("0x") else 10)) for x in args)
                if recognized(built):
                    hide(args[0].start,args[-1].end)
        if not arg.quote:
            continue
        if (v.lower().startswith("set") and sensitive(v[3:].lstrip("_")) or
                v.lower() in ("create_secret","store_secret","save_secret","createpassword")):
            hide(arg.start,arg.end)
        environment = (v.lower() == "getenv" or v.lower() in ("fetch", "get")
                       and i >= 2 and tokens[i-2].value.lower() in ("environ", "env"))
        if (environment or v.lower() in CALL_KEY or v.lower() == "define") and sensitive(arg.value, setting=environment):
            if (environment and end+2 < len(tokens) and tokens[end+1].value in ("??", "||", "?:", "or")
                    and tokens[end+2].quote):
                hide(tokens[end+2].start, tokens[end+2].end)
            j = first+1
            while j < end and tokens[j].value.isspace():
                j += 1
            if j < end and tokens[j].value == ",":
                j += 1
                while j < end and tokens[j].value.isspace():
                    j += 1
                if j+1 < end and tokens[j].value.lower() in ("e","n","b","x") and tokens[j+1].quote:
                    j += 1
                if j < end and tokens[j].quote:
                    hide(tokens[j].start,tokens[j].end)


BYTE_NUMBER = re.compile(r"(?:[0-9]{1,3}|0[xX][0-9a-fA-F]{1,2})")
URL = re.compile(r"""(?<![\w+.-])[a-zA-Z][\w+.-]*://[^\s"'\x60<>]*""")
SEGMENT = re.compile(r"[^/?&#=]+")
RAW_VALUE = re.compile(r"""(?:[=:\s>/?&#]|^)([A-Za-z0-9_-]{16,})(?=[\s'"\x60,;:=/?.<>#&}]|$)""")
CONNECTION_FIELD = re.compile(r"(?:^|[;\s])([\w.-]+)[ \t]*=[ \t]*")
CONNECTION_END = re.compile(r"[^;]*")
JSX = re.compile(r">([^<>{}]+)<")
SHELL_LITERAL = re.compile(r"""(?:^|\s)(?:[A-Za-z_][\w]*)[ \t]*(?:[?:+]?=)[ \t]*([A-Za-z0-9_+/=-]{16,})(?=[\s;#]|$)""")
JSX_WORD = re.compile(r"[A-Za-z0-9_+/=-]{16,}")


def addresses(text, opaque, hide):
    for match in URL.finditer(text):
        value = match.group()
        start = value.index("://")+3
        authority = value[start:]
        colon, slash, at = authority.find(":"), authority.find("/"), authority.rfind("@")
        port = (0 <= colon < slash and authority[colon+1:slash].isdigit()
                and (value.lower().startswith(("https:","http:")) or "." in authority[:colon]))
        if not port and 0 <= colon < at and (slash < 0 or colon < slash):
            hide(match.start()+start+colon+1,match.start()+start+at)
            start += at+1
        resource = value.find("/",start)
        if resource < 0:
            resource = value.find("?",start)
        if resource < 0:
            continue
        host = value[start:resource].lower()
        suffix = value[resource:]
        parts = list(SEGMENT.finditer(suffix))
        for n,piece in enumerate(parts):
            relay = (host == "hooks.slack.com" and parts[0].group()=="services" and n>=1 or
                     host.startswith("hooks.") and suffix.startswith("/services/") and n==len(parts)-1 or
                     host in ("discord.com","discordapp.com","canary.discord.com","ptb.discord.com")
                     and n>=2 and parts[n-2].group()=="webhooks")
            if relay or opaque(piece.group()):
                hide(match.start()+resource+piece.start(),match.start()+resource+piece.end())


def opaque_contexts(text, path, tokens, comments, opaque, hide):
    """Long random values only in data positions. Never scan a program identifier as a value."""
    field_name = field_classifier(path)
    data = path.endswith((".yaml",".yml",".properties",".ini",".cfg",".conf",".txt",".md",".rst"))
    shell = (path.endswith((".sh",".bash",".zsh",".mk")) or re.match(r"#![^\r\n]{0,192}\b(?:ba|da|z|k)?sh\b",text) or
             "makefile" in path.rsplit("/",1)[-1] or "dockerfile" in path.rsplit("/",1)[-1])
    if shell:
        for assignment in SHELL_LITERAL.finditer(text):
            if opaque(assignment[1]):
                hide(*assignment.span(1))
    if "dockerfile" in path.rsplit("/", 1)[-1]:
        for assignment in ENV_SPACE.finditer(text):
            if opaque(assignment[3]):
                hide(*assignment.span(3))
    if path.endswith((".jsx",".tsx")):
        for node in JSX.finditer(text):
            for word in JSX_WORD.finditer(text,node.start(1),node.end(1)):
                if opaque(word[0]):
                    hide(*word.span())
    for token in tokens:
        v = token.value
        if token.quote and "=" in v and (";" in v or " " in v):
            fields = list(CONNECTION_FIELD.finditer(v))
            for index, field in enumerate(fields):
                if field_name(field[1]):
                    end = fields[index+1].start() if index+1 < len(fields) else len(v)
                    value = CONNECTION_END.match(v, field.end(), end)
                    hide(token.start+value.start(), token.start+value.end())
        if token.quote and v.startswith(("/","./","../","?")) and not v.startswith("data:image/"):
            for part in SEGMENT.finditer(v):
                if opaque(part.group()):
                    hide(token.start+part.start(),token.start+part.end())
    cursor = 0
    for m in RAW_VALUE.finditer(text):
        before = text[m.start():m.start(1)]
        while cursor < len(comments) and comments[cursor][1] <= m.start(1):
            cursor += 1
        comment = cursor < len(comments) and comments[cursor][0] < m.start(1) < comments[cursor][1]
        left = text[max(0,m.start(1)-24):m.start(1)].rstrip()
        data_value = data and (left.endswith((":","=","-")) or not left and path.endswith((".txt",".md")))
        if (data_value or comment or before == ">" and text[m.end(1):m.end(1)+1] == "<") and opaque(m[1]):
            hide(*m.span(1))
