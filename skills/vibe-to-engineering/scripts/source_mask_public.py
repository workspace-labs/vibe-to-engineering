"""Token positions containing module paths, access-rule expressions or dependency versions."""
from source_mask_expr import BREAK, partners

RULE_CALLS = {'preauthorize','postauthorize','secured','rolesallowed'}
DEPENDENCIES = {'dependencies','devDependencies','peerDependencies','optionalDependencies','overrides','resolutions'}


def public_literals(tokens, path, suspicious):
    exempt = set()
    pairs = partners(tokens)
    code = [t for t in tokens if t.value not in BREAK or t.quote]
    for i,t in enumerate(code):
        if not t.quote:
            continue
        previous = code[i-1].value.lower() if i else ''
        caller = code[i-2].value.lower() if i >= 2 else ''
        if (previous in {'import','from','policy'} or previous == '(' and
                caller in RULE_CALLS | {'import','require','forname','loadclass','import_module'}):
            exempt.add((t.start,t.end))
    if not path.endswith('.json'):
        return exempt
    for i,t in enumerate(tokens[:-2]):
        if not t.quote or t.value not in DEPENDENCIES or tokens[i+1].value != ':':
            continue
        start = i+2
        while start < len(tokens) and tokens[start].value in BREAK:
            start += 1
        if start >= len(tokens) or tokens[start].value != '{' or start not in pairs:
            continue
        end = pairs[start]
        j = start+1
        while j < end:
            # Direct string entries are package names paired with versions/specifiers.
            if tokens[j].value in ('{','[') and not tokens[j].quote and j in pairs:
                j = pairs[j]+1
                continue
            if tokens[j].quote and not suspicious(tokens[j].value):
                exempt.add((tokens[j].start,tokens[j].end))
            j += 1
    return exempt
