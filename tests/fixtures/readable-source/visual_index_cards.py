CARDS = (
    {
        'key': 'cover',
        'title': 'First impression',
        'section': 'Opening',
        'token_label': 'Title word',
        'action': 'Look',
    },
    {
        'key': 'origin',
        'title': 'Where it began',
        'section': 'Opening',
        'token_label': 'Place word',
        'action': 'Read',
    },
    {
        'key': 'outline',
        'title': 'Route map',
        'section': 'Opening',
        'token_label': 'Heading word',
        'action': 'Locate',
    },
    {
        'key': 'stone',
        'title': 'Stone samples',
        'section': 'Materials',
        'token_label': 'Texture term',
        'action': 'Compare',
    },
    {
        'key': 'glass',
        'title': 'Glass studies',
        'section': 'Materials',
        'token_label': 'Colour term',
        'action': 'Compare',
    },
    {
        'key': 'paper',
        'title': 'Paper models',
        'section': 'Materials',
        'token_label': 'Shape term',
        'action': 'Trace',
    },
    {
        'key': 'plan',
        'title': 'First drawing',
        'section': 'Method',
        'token_label': 'Line term',
        'action': 'Follow',
    },
    {
        'key': 'fold',
        'title': 'Paper folding',
        'section': 'Method',
        'token_label': 'Fold term',
        'action': 'Try',
    },
    {
        'key': 'join',
        'title': 'Joining pieces',
        'section': 'Method',
        'token_label': 'Joint term',
        'action': 'Inspect',
    },
    {
        'key': 'finish',
        'title': 'Final surface',
        'section': 'Finish',
        'token_label': 'Finish term',
        'action': 'View',
    },
    {
        'key': 'photo',
        'title': 'Final image',
        'section': 'Finish',
        'token_label': 'Caption term',
        'action': 'Describe',
    },
    {
        'key': 'credits',
        'title': 'Contributors',
        'section': 'Finish',
        'token_label': 'Role term',
        'action': 'Read',
    },
)
def titles(section):
    cards = [card for card in CARDS if card["section"] == section]
    return [card["title"] for card in cards]

def card_for_key(key):
    for card in CARDS:
        if card["key"] == key:
            return card
    return None

def cue_line(key):
    card = card_for_key(key)
    if card is None:
        return "Choose a card"
    return card["action"] + " · " + card["token_label"]

def nearest_card(section, index):
    selected = [c for c in CARDS if c["section"] == section]
    if not selected:
        return None
    return selected[max(0, min(index, len(selected) - 1))]

def count_words(card):
    return len(card["title"].split())
