"""Field guide for the notebook reader."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReaderField:
    key: str
    title: str
    section: str
    description: str
    emptyText: str
    shortcut: str


FIELDS = (
    ReaderField(
        key="title",
        title="Notebook title",
        section="General",
        description="Identify this notebook in the shelf",
        emptyText="Untitled notebook",
        shortcut="t",
    ),
    ReaderField(
        key="spine",
        title="Spine text",
        section="Cover",
        description="Show a shorter title on the narrow edge",
        emptyText="Use the notebook title",
        shortcut="s",
    ),
    ReaderField(
        key="index",
        title="Page index",
        section="Pages",
        description="Find a page by its heading",
        emptyText="No headings yet",
        shortcut="i",
    ),
    ReaderField(
        key="ruling",
        title="Paper ruling",
        section="Paper",
        description="Choose which guide to print",
        emptyText="Plain paper",
        shortcut="r",
    ),
    ReaderField(
        key="marker",
        title="Page marker",
        section="Pages",
        description="Mark a page for the next session",
        emptyText="No page selected",
        shortcut="m",
    ),
    ReaderField(
        key="margin",
        title="Outer margin",
        section="Paper",
        description="Leave writing space on the outside",
        emptyText="Use standard spacing",
        shortcut="g",
    ),
    ReaderField(
        key="label",
        title="Cover label",
        section="Cover",
        description="Identify a notebook by subject",
        emptyText="No subject assigned",
        shortcut="l",
    ),
    ReaderField(
        key="binding",
        title="Binding type",
        section="Cover",
        description="Record how the pages are held together",
        emptyText="Unspecified binding",
        shortcut="b",
    ),
    ReaderField(
        key="crease",
        title="Fold guide",
        section="Paper",
        description="Place a light mark on the fold",
        emptyText="No fold guide",
        shortcut="f",
    ),
    ReaderField(
        key="volume",
        title="Volume number",
        section="General",
        description="Keep related notebooks in order",
        emptyText="First volume",
        shortcut="v",
    ),
)

def field_for(session, key):
    visible = session.get("visible_sections", ())
    for field in FIELDS:
        if field.key == key and (not visible or field.section in visible):
            return field
    return None


def display_token(field, value):
    if value is None:
        return field.emptyText
    return str(value).strip() or field.emptyText


def tokens_for_role(role, selected):
    fields = [field for field in FIELDS if field.key in selected]
    if role == "reader":
        return [field.title for field in fields]
    return [field.description for field in fields]


def password_prompt_caption(strings):
    return strings.get("passwordLabel", "Password")


def shortcut_for(key):
    return next((field.shortcut for field in FIELDS if field.key == key), None)
