"""Receipt parser v0.4.1.

Principles: never invent prices; mark how each price was obtained
(price_source = observed | ocr_corrected | column_paired); anything not
directly observed must not make a receipt 'processed'.
"""
import re, datetime
from common import norm

STORES = [('Pavi/Pama', r'PAMA|PAVI'), ('Eurospin', r'EUROSPIN'), ('Lidl', r'LIDL'),
          ('Smart - Birkirkara', r'SMART'), ("Carter's - Tarxien", r'CARTER'),
          ('Wenzhou - Gzira', r'WENZHOU')]
MONEY = r'\d{1,4}[,.]\d{2}'
PTOK = r'[0-9OoIl|]{1,4}[,.][0-9OoIl|]{2}'      # price token tolerant of O/l/I OCR confusions
FIX = str.maketrans('OoIl|', '00111')

TRAIL = re.compile(r'^(?:(?P<name>.*\S)\s+|)€?\s*(?P<price>' + PTOK + r')\s*[A-Z]?$')
PRICE_ONLY = re.compile(r'^€?\s*(?P<p>' + PTOK + r')\s*[A-Z]?$')
MULT_ONLY = re.compile(r'^(?P<q>\d{1,2})\s*x\s*(?P<u>' + MONEY + r')(?:\s*EUR)?(?:\s+(?P<t>' + MONEY + r'))?\s*[A-Z]?$', re.I)
NAME_MULT = re.compile(r'^(?P<name>.*[A-Za-z]{3}.*?)\s+(?P<q>\d{1,2})\s*x\s*(?P<u>' + MONEY + r')\s+(?P<t>' + MONEY + r')\s*[A-Z]?$', re.I)
NAME_QTY = re.compile(r'^(?P<name>.*[A-Za-z]{3}.*?)\s+x\s*(?P<q>\d{1,2})\s+(?P<t>' + MONEY + r')\s*[A-Z]?$', re.I)
BCRS = re.compile(r'\bBCRS\b|REFUNDABLE\s+DEPOSIT', re.I)
BAG = re.compile(r'\bSHOPPING\s+BAG\b', re.I)
# Words that mark a non-product line anywhere in it...
STRONG = re.compile(r'\b(?:BCRS|DEPOSIT|VAT|TAX|AMOUNT|POINTS|TRANSACTION|REFUNDABLE|THANK YOU|REGISTER|OPERATOR)\b', re.I)
# ...and words that only count at the start (so "Total Greek Yoghurt" is still a product).
WEAK = re.compile(r'^\W*(?:CARD|DATE|TIME|TEL|BOV|CASH|CHANGE|VISA|MASTERCARD|DEBIT|CREDIT|PAID|TENDER|ROUNDING)\b', re.I)
TOTAL_NAME = re.compile(r'^\W*(?:GRAND\s+|SUB\s*)?TOTAL(?:\s*EUR)?\W*$', re.I)
TOTAL_LABEL = re.compile(r'\b(?:AMOUNT\s*EUR|GRAND\s*TOTAL|TOTAL\s*EUR)\b', re.I)
TOL = 2  # cents


def cents(s):
    return round(float(s.replace(',', '.')) * 100)


def clean(s):
    s = s.replace('×', 'x').replace('\u00a0', ' ')
    s = re.sub(r'^[*#\s]+', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def split_price(s):
    """Return (name, cents, ocr_fixed) for a line ending in a price, else (None, None, False)."""
    m = TRAIL.match(s)
    if not m or not re.search(r'\d', m['price']):
        return None, None, False
    tok = m['price']
    fixed = tok.translate(FIX)
    return (m['name'] or '').strip(' *#-'), cents(fixed), fixed != tok


def line_amount(s):
    """Amount on a deposit/bag line; handles 'BCRS 2 x 0.10' with no explicit line total."""
    _, amt, _ = split_price(s)
    if amt is None:
        return None
    m = re.search(r'(\d+)\s*x\s*(' + MONEY + ')', s, re.I)
    if m and len(re.findall(MONEY, s)) == 1:
        return int(m[1]) * cents(m[2])
    return amt


def rejected(name):
    return bool(STRONG.search(name) or WEAK.match(name) or TOTAL_NAME.match(name))


def store_of(text):
    head = '\n'.join(text.splitlines()[:20]).upper()
    for name, pat in STORES:
        if re.search(pat, head):
            return name
    return 'Unknown'


def metadata(text):
    date = None; tx = None
    m = re.search(r'\b([0-3]\d)[-/.]([01]\d)[-/.](20\d\d)\b', text)
    if m:
        try:
            date = datetime.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    m = re.search(r'Transaction\s*Id\s*:?\s*(\d{6,16})', text, re.I)
    if m:
        tx = m[1]
    return date, tx


def find_total(rows):
    """Return (total_cents, label_row, price_row)."""
    for i, s in enumerate(rows):
        if TOTAL_LABEL.search(s):
            m = re.search(r'(' + MONEY + r')\s*$', s)
            if m:
                return cents(m[1]), i, i
            if i + 1 < len(rows):
                m = re.match(r'^€?\s*(' + MONEY + r')\s*$', rows[i + 1].strip())
                if m:
                    return cents(m[1]), i, i + 1
    return None, None, None


def gap_of(total, items, deposits, bags):
    if total is None:
        return None
    return total - sum(x['line_total'] for x in items) - sum(deposits) - sum(bags)


def pair_columns(seq, gap):
    """Pair a block of name-only rows with a block of price-only rows, in order.
    Accepted ONLY if the paired prices reconcile with the printed total."""
    prices = [e for e in seq if e['kind'] == 'price']
    if not prices:
        return None
    first = prices[0]['i']
    names = [e for e in seq if e['kind'] == 'name' and e['i'] < first]
    for k in range(min(len(prices), len(names)), 0, -1):
        if abs(gap - sum(p['amt'] for p in prices[:k])) <= TOL:
            return list(zip(names[-k:], prices[:k]))
    return None


def parse(text, layout_rows=None):
    store = store_of(text); date, tx = metadata(text)
    rows = layout_rows if layout_rows else [s.strip() for s in text.splitlines() if s.strip()]
    total, tlabel, tprice = find_total(rows)
    items = []; deposits = []; bags = []; warnings = []
    seq = []; mult_at = {}
    pending = None; last = None; after_total = False

    for i, raw in enumerate(rows):
        s = clean(raw)
        if not s or (tprice is not None and i == tprice and i != tlabel):
            continue
        if tlabel is not None and i >= tlabel and items:
            after_total = True

        mo = MULT_ONLY.match(s)
        if mo:
            q = int(mo['q']); u = cents(mo['u']); mult_at[i] = (q, u)
            if after_total or q < 2:
                continue
            if last and last[0] == 'product' and last[1]['quantity'] == 1 and abs(last[1]['line_total'] - q * u) <= TOL:
                last[1]['quantity'] = q; last[1]['unit_price'] = u      # multiplier printed AFTER its product
            elif last and last[0] == 'deposit':
                pass
            else:
                pending = (q, u)                                         # multiplier printed BEFORE its product
            continue

        if BCRS.search(s):
            amt = line_amount(s)
            if amt is None:
                seq.append(dict(i=i, kind='name', sub='deposit', text=s)); last = None
            else:
                deposits.append(amt); last = ('deposit', amt)
            continue
        if BAG.search(s):
            amt = line_amount(s)
            if amt is None:
                seq.append(dict(i=i, kind='name', sub='bag', text=s))
            else:
                bags.append(amt)
            last = None
            continue
        if after_total:
            continue

        pm = PRICE_ONLY.match(s)
        if pm and re.search(r'\d', pm['p']):
            seq.append(dict(i=i, kind='price', amt=cents(pm['p'].translate(FIX)))); last = None
            continue

        qty = 1; unit = None; fixed = False
        m = NAME_MULT.match(s)
        if m:
            name = m['name']; amt = cents(m['t']); q = int(m['q']); u = cents(m['u'])
            if abs(q * u - amt) <= TOL:
                qty, unit = q, u
            else:
                warnings.append(f'multiplier {q}x{u/100:.2f} does not match line total on "{name}"')
        else:
            m = NAME_QTY.match(s)
            if m:
                name = m['name']; amt = cents(m['t']); q = int(m['q'])
                if q > 0 and amt % q == 0:
                    qty, unit = q, amt // q
                else:
                    warnings.append(f'quantity {q} on "{name}" does not divide line total')
            else:
                name, amt, fixed = split_price(s)
                if amt is None:                       # name-only row: candidate for column pairing
                    if len(re.findall(r'[A-Za-z]', s)) >= 4 and not rejected(s):
                        seq.append(dict(i=i, kind='name', sub='product', text=s))
                    last = None
                    continue
        name = name.strip(' *#-')
        if not name or not re.search(r'[A-Za-z]{3}', name) or rejected(name):
            last = None
            continue
        if pending:
            q, u = pending; pending = None
            if qty == 1 and abs(q * u - amt) <= TOL:
                qty, unit = q, u
            else:
                warnings.append(f'multiplier {q}x{u/100:.2f} not attached to "{name}"')
        item = {'description': name, 'quantity': qty, 'unit_price': unit or amt, 'line_total': amt,
                'source_line': s, 'kind': 'product', 'price_source': 'ocr_corrected' if fixed else 'observed'}
        items.append(item); last = ('product', item)
    if pending:
        warnings.append(f'multiplier {pending[0]}x{pending[1]/100:.2f} not attached to any product')

    gap = gap_of(total, items, deposits, bags)
    if gap is not None and abs(gap) > TOL:
        pair = pair_columns(seq, gap)
        if pair:
            for n, p in pair:
                if n['sub'] == 'deposit':
                    deposits.append(p['amt'])
                elif n['sub'] == 'bag':
                    bags.append(p['amt'])
                else:
                    q, u = 1, p['amt']
                    mu = mult_at.get(n['i'] + 1)
                    if mu and mu[0] > 1 and abs(mu[0] * mu[1] - p['amt']) <= TOL:
                        q, u = mu
                    items.append({'description': n['text'].strip(' *#-'), 'quantity': q, 'unit_price': u,
                                  'line_total': p['amt'], 'source_line': n['text'], 'kind': 'product',
                                  'price_source': 'column_paired'})
            warnings.append('prices paired by column order (reconciles with total); verify against receipt')

    merged = {}
    for it in items:
        key = (norm(it['description']), it['unit_price'], it['price_source'])
        if key in merged:
            merged[key]['quantity'] += it['quantity']; merged[key]['line_total'] += it['line_total']
        else:
            merged[key] = it.copy()
    items = list(merged.values())
    return {'store': store, 'purchase_datetime': date, 'transaction_id': tx, 'total': total, 'items': items,
            'deposits': deposits, 'bags': bags, 'warnings': warnings,
            'reconciliation_gap': gap_of(total, items, deposits, bags)}


def decide_status(p, score):
    if p['store'] == 'Unknown' or p['total'] is None or not p['items'] or score < 40:
        return 'needs_rescan'
    gap = p['reconciliation_gap']
    if gap is None or abs(gap) > TOL:
        return 'partial'
    if p['warnings'] or any(i['price_source'] == 'column_paired' for i in p['items']):
        return 'partial'
    return 'processed'


def pick_best(a, b):
    """Choose the better of two parses of the same receipt (layout vs plain text)."""
    def key(p):
        g = p['reconciliation_gap']
        return (g is not None and abs(g) <= TOL, not p['warnings'], len(p['items']), -(abs(g) if g is not None else 10 ** 9))
    return a if key(a) >= key(b) else b
