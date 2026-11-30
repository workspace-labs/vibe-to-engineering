ROLES = (
    {
        'key': 'owner',
        'role': 'Owner',
        'surface': 'project',
        'label': 'Owner',
        'description': 'Owns the document',
    },
    {
        'key': 'author',
        'role': 'Author',
        'surface': 'chapter',
        'label': 'Author',
        'description': 'Creates the draft',
    },
    {
        'key': 'editor',
        'role': 'Editor',
        'surface': 'chapter',
        'label': 'Editor',
        'description': 'Coordinates wording',
    },
    {
        'key': 'reader',
        'role': 'Reader',
        'surface': 'page',
        'label': 'Reader',
        'description': 'Reads the sample',
    },
    {
        'key': 'mentor',
        'role': 'Mentor',
        'surface': 'workshop',
        'label': 'Mentor',
        'description': 'Explains a choice',
    },
    {
        'key': 'host',
        'role': 'Host',
        'surface': 'workshop',
        'label': 'Host',
        'description': 'Starts the session',
    },
    {
        'key': 'guide',
        'role': 'Guide',
        'surface': 'tour',
        'label': 'Guide',
        'description': 'Introduces exhibits',
    },
    {
        'key': 'artist',
        'role': 'Artist',
        'surface': 'plate',
        'label': 'Artist',
        'description': 'Illustrates the idea',
    },
    {
        'key': 'indexer',
        'role': 'Indexer',
        'surface': 'project',
        'label': 'Indexer',
        'description': 'Indexes topics',
    },
    {
        'key': 'speaker',
        'role': 'Speaker',
        'surface': 'panel',
        'label': 'Speaker',
        'description': 'Presents a topic',
    },
    {
        'key': 'scribe',
        'role': 'Scribe',
        'surface': 'panel',
        'label': 'Scribe',
        'description': 'Summarizes remarks',
    },
    {
        'key': 'visitor',
        'role': 'Visitor',
        'surface': 'tour',
        'label': 'Visitor',
        'description': 'Joins the tour',
    },
)
def legend_lines(surface):
    result = []
    for row in ROLES:
        if row["surface"] == surface:
            result.append(row["label"] + " — " + row["description"])
    return result

def choose_role(choices, role_key):
    for role in choices:
        if role["key"] == role_key:
            return role
    return None

def role_for_surface(role_key, surface):
    matches = [role for role in ROLES if role["surface"] == surface]
    return choose_role(matches, role_key)

def sorted_labels(surface):
    return sorted(legend_lines(surface), key=str.casefold)

def surface_summary():
    result = {}
    for item in ROLES:
        result[item["surface"]] = result.get(item["surface"], 0) + 1
    return result
