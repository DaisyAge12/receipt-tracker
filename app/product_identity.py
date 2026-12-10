"""Product-only name cleanup, independent of financial reconciliation."""
import re

_PRICE = r'(?:[0-9]{1,4}[.,][0-9]{2})'
_QTY = r'(?:[xX][. ]*\s*\d+(?:[.,]\d+)?)'
_TRAILING = re.compile(r'\s+' + _PRICE + r'\s*' + _QTY + r'\s*$', re.I)
_QTY_PRICE = re.compile(r'\s+' + _QTY + r'\s*' + _PRICE + r'\s*$', re.I)
_END_PRICE = re.compile(r'\s+' + _PRICE + r'\s*$')

def clean_description(raw):
    """Remove only recognizable trailing price/quantity fields; retain original elsewhere."""
    value = re.sub(r'\s+', ' ', str(raw or '')).strip()
    for pattern in (_TRAILING, _QTY_PRICE, _END_PRICE):
        cleaned = pattern.sub('', value).strip(' .,-')
        if cleaned != value:
            return cleaned
    return value

def identity_key(value):
    """Whitespace-insensitive identity for safe exact-equivalence matching only."""
    return re.sub(r'[^\w]+', '', clean_description(value).casefold())

def resolve_product(raw, catalog, aliases=None):
    """catalog: dict keyed by normalized names, values {'name': exact KitchenOwl name}.
    Never fuzzy-approve a product. Return None when unconfirmed.
    """
    aliases = aliases or {}
    clean = clean_description(raw)
    targets = {}
    for entry in catalog.values():
        if isinstance(entry, dict) and entry.get('name'):
            targets.setdefault(identity_key(entry['name']), set()).add(entry['name'])
    for alias, exact in aliases.items():
        targets.setdefault(identity_key(alias), set()).add(exact)
    matches = targets.get(identity_key(clean), set())
    return clean, next(iter(matches)) if len(matches) == 1 else None
