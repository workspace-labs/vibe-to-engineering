"""Field guide for the greenhouse reader."""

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
        key="bench",
        title="Bench number",
        section="Layout",
        description="Find the plant within the house",
        emptyText="No bench assigned",
        shortcut="b",
    ),
    ReaderField(
        key="tray",
        title="Seed tray",
        section="Layout",
        description="Keep one sowing batch together",
        emptyText="No tray selected",
        shortcut="t",
    ),
    ReaderField(
        key="species",
        title="Species name",
        section="Plant",
        description="Show the scientific name on a label",
        emptyText="Unidentified plant",
        shortcut="s",
    ),
    ReaderField(
        key="water",
        title="Watering note",
        section="Care",
        description="Read how to water this particular bed",
        emptyText="No note recorded",
        shortcut="w",
    ),
    ReaderField(
        key="shade",
        title="Shade cloth",
        section="Care",
        description="Record the cloth above the bed",
        emptyText="Open light",
        shortcut="h",
    ),
    ReaderField(
        key="vent",
        title="Window vent",
        section="Care",
        description="Identify the vent above a section",
        emptyText="No vent nearby",
        shortcut="v",
    ),
    ReaderField(
        key="pot",
        title="Pot size",
        section="Plant",
        description="Choose a container for the next move",
        emptyText="Size unknown",
        shortcut="p",
    ),
    ReaderField(
        key="row",
        title="Bench row",
        section="Layout",
        description="Read labels in their planted order",
        emptyText="First row",
        shortcut="r",
    ),
    ReaderField(
        key="sprout",
        title="Sprout date",
        section="Plant",
        description="Record when the seedling first appeared",
        emptyText="No sprout recorded",
        shortcut="g",
    ),
    ReaderField(
        key="stakes",
        title="Stake labels",
        section="Layout",
        description="Prepare the labels for this section",
        emptyText="No stakes needed",
        shortcut="k",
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
