"""Field guide for the gallery reader."""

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
        key="artist",
        title="Artist name",
        section="Attribution",
        description="Credit the person who made this piece",
        emptyText="Unknown artist",
        shortcut="a",
    ),
    ReaderField(
        key="frame",
        title="Frame style",
        section="Display",
        description="Describe the edge around the piece",
        emptyText="Unframed",
        shortcut="f",
    ),
    ReaderField(
        key="caption",
        title="Wall caption",
        section="Display",
        description="Tell visitors what is on the wall",
        emptyText="No caption written",
        shortcut="c",
    ),
    ReaderField(
        key="year",
        title="Creation year",
        section="Attribution",
        description="Place the work in its period",
        emptyText="Year unknown",
        shortcut="y",
    ),
    ReaderField(
        key="medium",
        title="Material",
        section="Attribution",
        description="Identify the materials used by the artist",
        emptyText="Media unspecified",
        shortcut="m",
    ),
    ReaderField(
        key="room",
        title="Gallery room",
        section="Location",
        description="Locate the work in the floor plan",
        emptyText="No room selected",
        shortcut="r",
    ),
    ReaderField(
        key="height",
        title="Hanging height",
        section="Display",
        description="Record the center of the frame",
        emptyText="Choose a height",
        shortcut="h",
    ),
    ReaderField(
        key="light",
        title="Lighting note",
        section="Display",
        description="Record the curator's lighting preference",
        emptyText="Ambient lighting",
        shortcut="l",
    ),
    ReaderField(
        key="label",
        title="Accession label",
        section="Location",
        description="Show the identifier beside the artwork",
        emptyText="Awaiting accession",
        shortcut="e",
    ),
    ReaderField(
        key="wall",
        title="Wall name",
        section="Location",
        description="Place related works on the same wall",
        emptyText="No wall selected",
        shortcut="w",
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
