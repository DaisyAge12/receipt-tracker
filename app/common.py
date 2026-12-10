import os,re,sqlite3,logging
from pathlib import Path
log=logging.getLogger('receipt.common')
DATA=Path(os.getenv('DATA_DIR','/data'))
def norm(s):return re.sub(r'\s+',' ',str(s).strip()).casefold()
def redact(text):
    text=re.sub(r'(?im)^(.*(?:card|visa|mastercard|account|iban).*?)$', '[payment detail redacted]',str(text))
    return text[:200000]
def db():
    DATA.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(str(DATA/'receipts.db'),timeout=30)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA busy_timeout=30000')
    c.execute('PRAGMA journal_mode=WAL')
    c.executescript('''CREATE TABLE IF NOT EXISTS receipts(
      id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT, text TEXT,store TEXT,total INTEGER,
      status TEXT NOT NULL DEFAULT 'pending',error TEXT,purchase_datetime TEXT,transaction_id TEXT,
      duplicate_of INTEGER,ocr_score REAL,review_reason TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT,receipt_id INTEGER,
      description TEXT,price INTEGER,match TEXT,quantity REAL,unit_price INTEGER,source_line TEXT,
      confidence REAL,kind TEXT,price_source TEXT);
    CREATE TABLE IF NOT EXISTS suggestions(id INTEGER PRIMARY KEY AUTOINCREMENT,receipt_id INTEGER,
      description TEXT,store TEXT,match TEXT,status TEXT DEFAULT 'pending');
    CREATE TABLE IF NOT EXISTS aliases(id INTEGER PRIMARY KEY AUTOINCREMENT,description TEXT UNIQUE,item TEXT);
    ''')
    # Upgrade old databases non-destructively when a required field is absent.
    required={'receipts':{'filename':'TEXT','text':'TEXT','store':'TEXT','total':'INTEGER','status':'TEXT','error':'TEXT','purchase_datetime':'TEXT','transaction_id':'TEXT','duplicate_of':'INTEGER','ocr_score':'REAL','review_reason':'TEXT'},'items':{'receipt_id':'INTEGER','description':'TEXT','price':'INTEGER','match':'TEXT','quantity':'REAL','unit_price':'INTEGER','source_line':'TEXT','confidence':'REAL','kind':'TEXT','price_source':'TEXT'},'suggestions':{'receipt_id':'INTEGER','description':'TEXT','store':'TEXT','match':'TEXT','status':'TEXT'}}
    for table,columns in required.items():
        existing={r['name'] for r in c.execute(f'PRAGMA table_info({table})')}
        for column,typ in columns.items():
            if column not in existing:c.execute(f'ALTER TABLE {table} ADD COLUMN {column} {typ}')
    c.commit();return c
def catalog():
    path=Path(os.getenv('CATALOG_PATH',str(DATA/'catalog.md')))
    if not path.is_file():raise FileNotFoundError(f'Catalog not found: {path}')
    result={}; section=None
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):section=line[3:].strip();continue
        if not line.lstrip().startswith('- ') or not section or section.lower()=='aliases':continue
        name=re.sub(r'\s*\(seasonal\)\s*$','',line.strip()[2:],flags=re.I).strip()
        if not name:continue
        k=norm(name); result.setdefault(k,{'name':name,'stores':[]})['stores'].append(section)
    return result
