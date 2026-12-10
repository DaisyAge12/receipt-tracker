import sqlite3,re,unicodedata,datetime
from pathlib import Path
DB='/data/receipts.sqlite'
def db():
 Path('/data').mkdir(parents=True,exist_ok=True)
 c=sqlite3.connect(DB,timeout=30);c.row_factory=sqlite3.Row
 c.execute('PRAGMA journal_mode=WAL');c.execute('PRAGMA busy_timeout=30000')
 c.executescript('''CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY,fingerprint TEXT UNIQUE,text TEXT,store TEXT,total INTEGER,status TEXT DEFAULT 'pending',error TEXT);
 CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,receipt_id INTEGER,description TEXT,price INTEGER,match TEXT);
 CREATE TABLE IF NOT EXISTS suggestions(id INTEGER PRIMARY KEY,receipt_id INTEGER,description TEXT,store TEXT,match TEXT,status TEXT DEFAULT 'pending');
 CREATE TABLE IF NOT EXISTS aliases(description TEXT PRIMARY KEY,item TEXT);''')
 for table,cols in {'receipts':{'created_at':'TEXT','purchase_datetime':'TEXT','transaction_id':'TEXT','duplicate_of':'INTEGER','ocr_score':'REAL','review_reason':'TEXT'},'items':{'quantity':'REAL','unit_price':'INTEGER','source_line':'TEXT','confidence':'REAL','kind':'TEXT','price_source':'TEXT'}}.items():
  existing={r[1] for r in c.execute(f'PRAGMA table_info({table})')}
  for col,typ in cols.items():
   if col not in existing:c.execute(f'ALTER TABLE {table} ADD COLUMN {col} {typ}')
 c.execute('CREATE INDEX IF NOT EXISTS idx_receipt_transaction ON receipts(store,purchase_datetime,transaction_id)')
 c.commit();return c
def norm(s):return re.sub(r'\s+',' ',re.sub(r'[^\w ]',' ',unicodedata.normalize('NFKC',s).casefold())).strip()
def catalog():
 p=Path('/groceries/catalog.md')
 if not p.is_file():raise FileNotFoundError('catalog.md unavailable; stopping')
 result={};section=''
 for line in p.read_text(encoding='utf-8-sig').splitlines():
  m=re.match(r'^#{2,4}\s+(.+)$',line)
  if m:section=m.group(1).strip();continue
  if line.strip().startswith('- ') and section and section.lower()!='aliases':
   item=re.sub(r'\s*\(seasonal\)$','',line.strip()[2:],flags=re.I)
   result.setdefault(norm(item),{'name':item,'stores':[]})['stores'].append(section)
 return result
def redact(text):
 out=[];skip=False
 for line in text.splitlines():
  if re.search(r'\b(CARD\s*N|CARD\s*NUMBER|LOYALTY\s*(?:NO|NUMBER)|PREVIOUS POINTS|CURRENT POINTS|SPENT POINTS|SHOPPING POINTS)\b',line,re.I):
   skip=True;out.append('[REDACTED]');continue
  if skip and (re.search(r'\b(THANK YOU|AMOUNT EUR|BCRS/RT)\b',line,re.I)) :skip=False
  if skip:out.append('[REDACTED]');continue
  line=re.sub(r'\b(?:\d[ -]?){12,19}\b','[REDACTED]',line)
  out.append(line)
 return '\n'.join(out)
def utcnow():return datetime.datetime.now(datetime.timezone.utc).isoformat()
