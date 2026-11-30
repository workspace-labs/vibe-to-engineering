SORTS = (
    {
        'key': 'single',
        'token_type': 'word',
        'title': 'One word',
        'example': 'blue',
        'group': 'Length',
    },
    {
        'key': 'compound',
        'token_type': 'word',
        'title': 'Compound',
        'example': 'bookcase',
        'group': 'Length',
    },
    {
        'key': 'pair',
        'token_type': 'phrase',
        'title': 'A pair',
        'example': 'blue sky',
        'group': 'Length',
    },
    {
        'key': 'noun',
        'token_type': 'word',
        'title': 'Noun',
        'example': 'cloud',
        'group': 'Grammar',
    },
    {
        'key': 'verb',
        'token_type': 'word',
        'title': 'Verb',
        'example': 'drift',
        'group': 'Grammar',
    },
    {
        'key': 'adjective',
        'token_type': 'word',
        'title': 'Adjective',
        'example': 'gentle',
        'group': 'Grammar',
    },
    {
        'key': 'article',
        'token_type': 'word',
        'title': 'Article',
        'example': 'the',
        'group': 'Grammar',
    },
    {
        'key': 'place',
        'token_type': 'phrase',
        'title': 'Place',
        'example': 'at home',
        'group': 'Meaning',
    },
    {
        'key': 'time',
        'token_type': 'phrase',
        'title': 'Time',
        'example': 'at noon',
        'group': 'Meaning',
    },
    {
        'key': 'colour',
        'token_type': 'word',
        'title': 'Colour',
        'example': 'amber',
        'group': 'Meaning',
    },
    {
        'key': 'shape',
        'token_type': 'word',
        'title': 'Shape',
        'example': 'oval',
        'group': 'Meaning',
    },
    {
        'key': 'pause',
        'token_type': 'mark',
        'title': 'Pause',
        'example': 'comma',
        'group': 'Punctuation',
    },
)
def collect_words(group):
    return [row["example"] for row in SORTS if row["group"] == group]

def human_label(key):
    row = next((r for r in SORTS if r["key"] == key), None)
    if row is None:
        return "Word sort"
    return row["title"]

def groups_for_token(token_type):
    return sorted({
        row["group"]
        for row in SORTS
        if row["token_type"] == token_type
    })

def example_pairs(group):
    return [
        (row["title"], row["example"])
        for row in SORTS
        if row["group"] == group
    ]

def token_card(token):
    return human_label(token.key) + " · " + token.text
