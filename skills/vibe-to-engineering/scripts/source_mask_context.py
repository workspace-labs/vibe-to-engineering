"""Literal values in call, comparison, command and address contexts."""
import re

from source_mask_expr import partners, sensitive


CALL_KEY = {"setheader", "addheader", "setitem", "set", "put", "append", "insert", "add",
            "set_config", "setattribute", "add_header", "set_header", "set_item", "setvalue"}
COMPARE = {"==", "===", "!=", "!=="}


def calls_and_comparisons(tokens, recognized, hide):
    pairs = partners(tokens)
    switches = []
    for i,t in enumerate(tokens):
        v = t.value
        if switches and i > switches[-1]:
            switches.pop()
        if i+1 >= len(tokens):
            continue
        if v.lower() == "switch" and tokens[i+1].value == "(":
            close = pairs.get(i+1)
            if close and close+1 in pairs and any(sensitive(arg.value) for arg in tokens[i+2:close]):
                switches.append(pairs[close+1])
        if switches and v.lower() == "case" and tokens[i+1].quote:
            hide(tokens[i+1].start,tokens[i+1].end)
        if i and v in COMPARE and (tokens[i+1].quote and sensitive(tokens[i-1].value)
                                   or tokens[i-1].quote and sensitive(tokens[i+1].value)):
            target = tokens[i+1] if tokens[i+1].quote else tokens[i-1]
            hide(target.start,target.end)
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
            if args and all(x.value.isascii() and x.value.isdigit() and len(x.value) <= 3 for x in args):
                built = "".join(chr(int(x.value)) for x in args)
                if recognized(built):
                    hide(args[0].start,args[-1].end)
        if not arg.quote:
            continue
        if (v.lower().startswith("set") and sensitive(v[3:].lstrip("_")) or
                v.lower() in ("create_secret","store_secret","save_secret","createpassword")):
            hide(arg.start,arg.end)
        if v.lower() in CALL_KEY and sensitive(arg.value):
            j = first+1
            if j < end and tokens[j].value == ",":
                j += 1
                while j < end and tokens[j].value.isspace():
                    j += 1
                if j+1 < end and tokens[j].value.lower() in ("e","n","b","x") and tokens[j+1].quote:
                    j += 1
                if j < end and tokens[j].quote:
                    hide(tokens[j].start,tokens[j].end)


URL = re.compile(r"""(?<![\w+.-])[a-zA-Z][\w+.-]*://[^\s"'\x60<>]*""")
SEGMENT = re.compile(r"[^/?&#=]+")
RAW_VALUE = re.compile(r"""(?:[=:\s>/?&#]|^)([A-Za-z0-9_-]{16,})(?=[\s'"\x60,;:=/?.<>#&}]|$)""")
CONNECTION = re.compile(r"(?:^|;)\s*([\w .-]+)=([^;]+)")


def addresses(text, opaque, hide):
    for match in URL.finditer(text):
        value = match.group()
        start = value.index("://")+3
        host_end = re.search(r"[?#]",value[start:])
        authority = value[start:start+host_end.start()] if host_end else value[start:]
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
    data = path.endswith((".yaml",".yml",".properties",".ini",".cfg",".conf",".txt",".md",".rst"))
    for token in tokens:
        v = token.value
        if token.quote and ";" in v:
            for pair in CONNECTION.finditer(v):
                if sensitive(pair[1]):
                    hide(token.start+pair.start(2),token.start+pair.end(2))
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
