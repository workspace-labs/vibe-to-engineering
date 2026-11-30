"""Field guide for the bookbindery reader."""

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
        key="signature",
        title="Signature count",
        section="Gathering",
        description="Count the sheets in one section",
        emptyText="Count pending",
        shortcut="s",
    ),
    ReaderField(
        key="thread",
        title="Thread color",
        section="Sewing",
        description="Match the thread to the binding",
        emptyText="Undyed thread",
        shortcut="t",
    ),
    ReaderField(
        key="guard",
        title="Paper guard",
        section="Gathering",
        description="Protect a narrow fold during sewing",
        emptyText="No guard fitted",
        shortcut="g",
    ),
    ReaderField(
        key="kettle",
        title="Kettle stitch",
        section="Sewing",
        description="Mark the joining stitch at an end",
        emptyText="Plain stitch",
        shortcut="k",
    ),
    ReaderField(
        key="cover",
        title="Cover material",
        section="Finishing",
        description="Record the material chosen for the case",
        emptyText="Paper cover",
        shortcut="c",
    ),
    ReaderField(
        key="cloth",
        title="Spine cloth",
        section="Finishing",
        description="Choose a cloth for the spine",
        emptyText="No cloth selected",
        shortcut="l",
    ),
    ReaderField(
        key="edge",
        title="Edge finish",
        section="Finishing",
        description="Describe the cut of the page edges",
        emptyText="Untrimmed edge",
        shortcut="e",
    ),
    ReaderField(
        key="press",
        title="Press station",
        section="Gathering",
        description="Show where the gathered sheets rest",
        emptyText="No press selected",
        shortcut="p",
    ),
    ReaderField(
        key="seam",
        title="Seam allowance",
        section="Sewing",
        description="Leave enough thread for the next pass",
        emptyText="Standard allowance",
        shortcut="a",
    ),
    ReaderField(
        key="board",
        title="Board thickness",
        section="Finishing",
        description="Select boards for the case",
        emptyText="Thickness unspecified",
        shortcut="b",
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
