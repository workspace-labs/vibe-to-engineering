"""Collect the selected sections of a current plan. Old unmarked documents pass through."""
from html.parser import HTMLParser
from xml.etree.ElementTree import TreeBuilder

CURRENT = "v2e-plan-4"
VOID = {"br", "col", "hr", "img", "meta"}


def is_current_form(attrs):
    classes = (attrs.get("class") or "").split()
    if any(word.startswith("v2e-plan-") and word != CURRENT for word in classes):
        raise ValueError("unsupported plan form marker; regenerate the plan from its project")
    return CURRENT in classes


def wording(node):
    return " ".join("".join(node.itertext()).split())


class Sections(HTMLParser):
    def __init__(self, document, wanted):
        super().__init__(convert_charrefs=True)
        self.current = False
        self.wanted = wanted
        self.forms = {}
        self.tags = []
        self.builder = None
        self.key = None
        self.feed(document)
        self.close()
        if self.builder is not None:
            raise ValueError("unclosed plan section")

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html" and is_current_form(attrs):
            self.current = True
        if not self.current:
            return
        if tag == "section" and attrs.get("id") in self.wanted:
            key = attrs["id"]
            if self.builder is not None or key in self.forms:
                raise ValueError("duplicate or nested plan section")
            self.key = key
            self.builder = TreeBuilder()
        if self.builder is not None:
            self.builder.start(tag, attrs)
            if tag in VOID:
                self.builder.end(tag)
            else:
                self.tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.builder is None:
            return
        if not self.tags or self.tags.pop() != tag:
            raise ValueError("mismatched markup in plan section")
        self.builder.end(tag)
        if not self.tags:
            self.forms[self.key] = self.builder.close()
            self.builder = None

    def handle_data(self, data):
        if self.builder is not None:
            self.builder.data(data)
