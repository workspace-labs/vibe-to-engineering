"""Identify measured plans and refuse the retired 0.8.0-dev form before use."""
from html.parser import HTMLParser
import re

CURRENT = "v2e-plan-5"
RETIRED = {"v2e-plan-2", "v2e-plan-3", "v2e-plan-4"}
SCOPE_SENTENCE = "vibe prepares your folders. It does not check your code for mistakes or security problems."


class PublicFormError(ValueError):
    """A fixed form instruction that is safe to show for confidential plans."""


class EarlierPlan(PublicFormError):
    def __init__(self):
        super().__init__("This plan was made by an earlier version of vibe. A new plan is needed.")


def check_form_tag(tag, attrs):
    """Check the form marker and recognize old sections even when the marker is missing."""
    if (attrs.get("id") or "").casefold() in ("important-files", "outside-structure", "access-review", "key-notice"):
        raise EarlierPlan()
    if tag != "html":
        return False
    classes = (attrs.get("class") or "").split()
    if RETIRED.intersection(classes):
        raise EarlierPlan()
    if any(word.startswith("v2e-plan-") and word != CURRENT for word in classes):
        raise ValueError("unsupported plan form marker; regenerate the plan from its project")
    return CURRENT in classes


class FormCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current_form = False
        self.found_scope = False
        self.scope_tail = ""
        self.ignored_element = None
        self.cover_depth = 0
        self.cover_count = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "section":
            cover = attrs.get("id") == "summary" and "sheet" in (attrs.get("class") or "").split()
            if cover:
                self.cover_count += 1
                self.scope_tail = ""
            if cover or self.cover_depth:
                self.cover_depth += 1
        if check_form_tag(tag, attrs):
            self.current_form = True
        if self.ignored_element is None and tag in ("head", "style", "script", "template"):
            self.ignored_element = tag

    def handle_endtag(self, tag):
        if tag == "section" and self.cover_depth:
            self.cover_depth -= 1
        if tag == self.ignored_element:
            self.ignored_element = None

    def handle_data(self, text):
        if self.cover_depth and self.current_form and not self.found_scope and self.ignored_element is None:
            # Inline markup can split the sentence. Keep only enough text to match the next piece.
            words = re.sub(r"[ \t\r\n\f]+", " ", self.scope_tail + text)
            self.found_scope = SCOPE_SENTENCE in words
            self.scope_tail = words[-len(SCOPE_SENTENCE):]

    def close(self):
        super().close()
        if self.current_form and self.cover_count > 1:
            raise PublicFormError("This plan has more than one summary cover. Keep the cover from the current plan template.")
        if self.current_form and not self.found_scope:
            raise PublicFormError("This plan is missing the required scope sentence. "
                                  "Restore the sentence from the current plan template.")


def check_plan_form(document, *, require_current=False):
    parser = FormCheck()
    parser.feed(document)
    parser.close()
    if require_current and not parser.current_form:
        raise PublicFormError("Use the current plan template. Only an already approved older plan can omit its marker.")
    return parser.current_form
