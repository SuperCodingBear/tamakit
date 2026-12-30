"""Only aliases that unambiguously name one public original."""
from . import policy

EXACT = {'P1/ja':'P1J', 'P2/ja':'P2J'}


class EditionError(Exception):
    pass


def canonical(spec):
    key = EXACT.get(spec, spec)
    if key not in policy.CLASSIC:
        raise EditionError(policy.UNSUPPORTED)
    return key


def resolve(spec, found):
    key = canonical(spec)
    if key not in found:
        raise EditionError(f'Add your own matching file for {key}.')
    return found[key]


def buildable(found):
    result = []
    for key in policy.CLASSIC:
        spec = next((name for name, value in EXACT.items() if value == key), key)
        result.append(dict(edition=spec.split('/')[0], language='ja' if key.endswith('J') else 'en',
                           family=key[:2], title=key, spec=spec, id=key, owned=key in found,
                           ok=key in found, needs=None if key in found else 'Add your own '+key+' file'))
    return result
