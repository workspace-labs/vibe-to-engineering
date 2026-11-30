SESSIONS = (
    {
        'key': 'welcome',
        'session_type': 'opening',
        'label': 'Welcome',
        'location': 'Main hall',
        'display_role': 'Chair',
    },
    {
        'key': 'course',
        'session_type': 'lesson',
        'label': 'Short course',
        'location': 'Studio',
        'display_role': 'Teacher',
    },
    {
        'key': 'practice',
        'session_type': 'lesson',
        'label': 'Guided practice',
        'location': 'Lab',
        'display_role': 'Facilitator',
    },
    {
        'key': 'tea',
        'session_type': 'break',
        'label': 'Tea break',
        'location': 'Atrium',
        'display_role': 'Host',
    },
    {
        'key': 'reading',
        'session_type': 'discussion',
        'label': 'Reading group',
        'location': 'Library',
        'display_role': 'Reader',
    },
    {
        'key': 'poster',
        'session_type': 'showcase',
        'label': 'Poster viewing',
        'location': 'Gallery',
        'display_role': 'Presenter',
    },
    {
        'key': 'lunch',
        'session_type': 'break',
        'label': 'Lunch',
        'location': 'Cafe',
        'display_role': 'Host',
    },
    {
        'key': 'walk',
        'session_type': 'outing',
        'label': 'Collection walk',
        'location': 'Garden',
        'display_role': 'Guide',
    },
    {
        'key': 'design',
        'session_type': 'lesson',
        'label': 'Design activity',
        'location': 'Studio',
        'display_role': 'Teacher',
    },
    {
        'key': 'demo',
        'session_type': 'showcase',
        'label': 'Desk demonstrations',
        'location': 'Lab',
        'display_role': 'Presenter',
    },
    {
        'key': 'review',
        'session_type': 'discussion',
        'label': 'Peer review',
        'location': 'Library',
        'display_role': 'Reader',
    },
    {
        'key': 'close',
        'session_type': 'closing',
        'label': 'Closing remarks',
        'location': 'Main hall',
        'display_role': 'Chair',
    },
)
def group_by_location(sessions):
    groups = {}
    for session in sessions:
        location = session["location"]
        groups.setdefault(location, []).append(session)
    return groups

def session_labels(location):
    sessions = group_by_location(SESSIONS).get(location, [])
    return [session["label"] for session in sessions]

def for_role(role):
    return [
        item
        for item in SESSIONS
        if item["display_role"].casefold() == role.casefold()
    ]

def describe_session(key):
    for session in SESSIONS:
        if session["key"] == key:
            return "{label} in {location}".format(**session)
    return "Session not listed"

def session_count(session_type):
    return sum(1 for item in SESSIONS if item["session_type"] == session_type)
