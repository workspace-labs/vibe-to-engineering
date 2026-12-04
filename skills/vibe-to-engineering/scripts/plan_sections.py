"""Identify measured plans and refuse the retired 0.8.0-dev form before use."""
from html.parser import HTMLParser

CURRENT = "v2e-plan-5"
RETIRED = {"v2e-plan-2", "v2e-plan-3", "v2e-plan-4"}


class EarlierPlan(ValueError):
    def __init__(self):
        super().__init__("This plan was made by an earlier version of vibe. A new plan is needed.")


def check_form_tag(tag, attrs):
    """Check the form marker and recognize old sections even when the marker is missing."""
    if tag == "section" and attrs.get("id") in ("important-files", "outside-structure", "access-review"):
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
    def handle_starttag(self, tag, attrs):
        check_form_tag(tag, dict(attrs))


def check_plan_form(document):
    parser = FormCheck()
    parser.feed(document)
    parser.close()
