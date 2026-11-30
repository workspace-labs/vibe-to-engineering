"""Field guide for the rehearsal reader."""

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
        key="cue",
        title="Opening cue",
        section="Performance",
        description="Tell the reader when the scene starts",
        emptyText="No opening cue",
        shortcut="c",
    ),
    ReaderField(
        key="prop",
        title="Prop notes",
        section="Stage",
        description="List objects needed before the scene",
        emptyText="No props listed",
        shortcut="p",
    ),
    ReaderField(
        key="cast",
        title="Cast list",
        section="People",
        description="Show who is present in a scene",
        emptyText="Cast undecided",
        shortcut="a",
    ),
    ReaderField(
        key="standby",
        title="Standby line",
        section="Performance",
        description="Prepare the actor for the entrance",
        emptyText="No standby call",
        shortcut="s",
    ),
    ReaderField(
        key="wing",
        title="Stage wing",
        section="Stage",
        description="Choose which side the actor enters from",
        emptyText="Either side",
        shortcut="w",
    ),
    ReaderField(
        key="voice",
        title="Voice note",
        section="People",
        description="Remember the requested speaking style",
        emptyText="Natural voice",
        shortcut="v",
    ),
    ReaderField(
        key="mark",
        title="Floor mark",
        section="Stage",
        description="Find the starting place on stage",
        emptyText="Unmarked floor",
        shortcut="m",
    ),
    ReaderField(
        key="line",
        title="First line",
        section="Performance",
        description="Identify the opening line of dialogue",
        emptyText="Silent entrance",
        shortcut="l",
    ),
    ReaderField(
        key="partner",
        title="Scene partner",
        section="People",
        description="Identify who shares the scene",
        emptyText="Solo scene",
        shortcut="n",
    ),
    ReaderField(
        key="exit",
        title="Exit cue",
        section="Performance",
        description="Tell the actor when to leave",
        emptyText="End of scene",
        shortcut="e",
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
