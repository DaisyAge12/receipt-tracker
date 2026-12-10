import sqlite3, re, unicodedata
from pathlib import Path
DB = '/data/receipts.sqlite'
def db():
    Path('/data').mkdir(exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL')
    c.executescript('''CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE, text TEXT, store TEXT, total INTEGER, status TEXT DEFAULT 'pending', error TEXT);
    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, receipt_id INTEGER, description TEXT, price INTEGER, match TEXT);
    CREATE TABLE IF NOT EXISTS suggestions(id INTEGER PRIMARY KEY, receipt_id INTEGER, description TEXT, store TEXT, match TEXT, status TEXT DEFAULT 'pending');
    CREATE TABLE IF NOT EXISTS aliases(description TEXT PRIMARY KEY, item TEXT);''')
    return c
def norm(s):
    return re.sub(r'\s+', ' ', re.sub(r'[^\w ]', ' ', unicodedata.normalize('NFKC', s).casefold())).strip()
def catalog():
    f = Path('/groceries/catalog.md')
    if not f.exists(): raise FileNotFoundError('catalog.md unavailable; no fallback permitted')
    result = {}; section = ''
    for line in f.read_text(encoding='utf-8-sig').splitlines():
        m = re.match(r'^#{2,4}\s+(.+)$', line)
        if m: section = m.group(1).strip(); continue
        if line.strip().startswith('- ') and section and section.lower() != 'aliases':
            item = re.sub(r'\s*\(seasonal\)$', '', line.strip()[2:], flags=re.I)
            result.setdefault(norm(item), {'name': item, 'stores': []})['stores'].append(section)
    return result
def store_of(text):
    head = '\n'.join(text.splitlines()[:12]).upper()
    for name, pattern in [('Pavi/Pama','PAMA|PAVI'),('Eurospin','EUROSPIN'),('Lidl','LIDL'),('Smart - Birkirkara','SMART'),("Carter's - Tarxien",'CARTER'),('Wenzhou - Gzira','WENZHOU')]:
        if re.search(pattern, head): return name
    return 'Unknown'
def money(s): return round(float(s.replace(',', '.')) * 100)
def extract(text):
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    store = store_of(text); total = None; products = []
    for i, line in enumerate(lines):
        if re.match(r'^(AMOUNT EUR|TOTAL|GRAND TOTAL)\b', line, re.I):
            m = re.search(r'(\d+[.,]\d{2})$', line)
            if not m and i + 1 < len(lines): m = re.fullmatch(r'(\d+[.,]\d{2})', lines[i+1])
            if m: total = money(m.group(1))
            break
        m = re.match(r'^(.{3,}?)\s+(\d+[.,]\d{2})\s*[A-Z]?$', line)
        if m and not re.match(r'^(DATE|TIME|TAX|VAT|OPERATOR|REGISTER|CARD|TRANSACTION|BOV|\d+\s*[x×])', m.group(1), re.I):
            products.append((m.group(1), money(m.group(2)))); continue
        if store == 'Pavi/Pama' and i+1 < len(lines) and re.fullmatch(r'\d+[.,]\d{2}\s*[A-Z]', lines[i+1]) and not re.match(r'^(DATE|TIME|TAX|VAT|OPERATOR|REGISTER|CARD|TRANSACTION|BOV|\d+\s*[x×])', line, re.I):
            products.append((line, money(lines[i+1].split()[0])))
    return store, total, products
