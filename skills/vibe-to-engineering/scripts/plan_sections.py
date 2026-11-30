"""Collect the selected sections of a current plan. Old unmarked documents pass through."""
from html.parser import HTMLParser
from xml.etree.ElementTree import TreeBuilder

CURRENT = "v2e-plan-4"
VOID = {"br", "col", "hr", "img", "meta"}
PRINTED = {"important-files", "outside-structure", "key-notice"}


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
        self.parents = []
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
        # Track enclosing elements even outside the collected sections. A styled
        # sibling in the cover's totals table must not affect its key notice.
        _, styled, protected = self.parents[-1] if self.parents else (None, False, False)
        styled |= "style" in attrs
        protected |= attrs.get("id") in PRINTED
        if protected and styled:
            raise ValueError("inline style on a required reading section, its contents or its ancestor")
        if tag not in VOID:
            self.parents.append((tag, styled, protected))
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
            # In HTML, a trailing slash does not close a non-void HTML element.
            # Keep its visibility ancestry until an actual closing tag arrives.
            self.handle_endtag(tag, close_parent=False)

    def handle_endtag(self, tag, close_parent=True):
        if close_parent and self.parents and self.parents[-1][0] == tag:
            self.parents.pop()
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
