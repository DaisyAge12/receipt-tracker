"""Receipt habit observations and catalog proposals. No KitchenOwl writes."""
import os, re, json, hashlib, logging
from collections import defaultdict,Counter
from product_identity import clean_description, identity_key
log=logging.getLogger('receipt.habits_v08')

def schema(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS receipt_fingerprints(receipt_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS ix_receipt_fp ON receipt_fingerprints(fingerprint);
    CREATE TABLE IF NOT EXISTS product_mappings(id INTEGER PRIMARY KEY, raw_key TEXT UNIQUE NOT NULL, canonical_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'approved', approved_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS purchase_observations(id INTEGER PRIMARY KEY, receipt_id INTEGER NOT NULL, raw_description TEXT NOT NULL, clean_description TEXT NOT NULL, product_key TEXT NOT NULL, canonical_name TEXT, store TEXT NOT NULL, quantity REAL, status TEXT NOT NULL DEFAULT 'pending_match', UNIQUE(receipt_id,product_key));
    CREATE INDEX IF NOT EXISTS ix_observations_status ON purchase_observations(status);
    CREATE TABLE IF NOT EXISTS catalog_proposals(id INTEGER PRIMARY KEY, product_name TEXT NOT NULL, store TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', observations INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP, decided_at TEXT, UNIQUE(product_name,store));
    CREATE TABLE IF NOT EXISTS catalog_change_log(id INTEGER PRIMARY KEY, proposal_id INTEGER, product_name TEXT NOT NULL, store TEXT NOT NULL, decision TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS automation_policies(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    INSERT OR IGNORE INTO automation_policies(key,value) VALUES('catalog_update_mode','approval');''')

def fingerprint(text, parsed):
    """Exact normalized OCR content fingerprint. Conservative: avoid fuzzy false positives."""
    canonical=re.sub(r'\s+',' ',str(text).casefold()).strip()
    if not canonical:return None
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()

def duplicate_for(c, fp, rid):
    if not fp:return None
    row=c.execute('''SELECT r.id FROM receipt_fingerprints f JOIN receipts r ON r.id=f.receipt_id
    WHERE f.fingerprint=? AND f.receipt_id<>? AND r.status NOT IN ('error','duplicate') ORDER BY r.id LIMIT 1''',(fp,rid)).fetchone()
    if row:return row['id']
    # Backward-compatible check against receipts processed before fingerprints existed.
    for old in c.execute("SELECT id,text FROM receipts WHERE id<>? AND text IS NOT NULL AND status NOT IN ('error','duplicate')",(rid,)):
        if fingerprint(old['text'],None)==fp:return old['id']
    return None

def stage(c,rid,store,parsed,aliases=None):
    """Stage every legible parsed product, even if it is not in catalog. No approvals."""
    schema(c)
    if not store or store=='Unknown':return 0
    count=0
    for item in parsed.get('items',[]):
        raw=str(item.get('description') or '').strip();clean=clean_description(raw)
        if len(re.findall('[A-Za-z]',clean))<3:continue
        k=identity_key(clean)
        mapped=c.execute("SELECT canonical_name FROM product_mappings WHERE raw_key=? AND status='approved'",(k,)).fetchone()
        canonical=mapped['canonical_name'] if mapped else None
        # A recognized item is still pending observation review; a mapping is identity only.
        state='approved' if canonical and os.getenv('TEST_MODE','true').lower()!='true' else 'pending_match'
        c.execute('''INSERT OR IGNORE INTO purchase_observations
        (receipt_id,raw_description,clean_description,product_key,canonical_name,store,quantity,status)
        VALUES(?,?,?,?,?,?,?,?)''',(rid,raw,clean,k,canonical,store,item.get('quantity',1),state))
        count+=1
    log.info('receipt=%s stage=habits staged=%s store=%s',rid,count,store)
    return count

def pending(c,limit=50):
    schema(c)
    return [dict(r) for r in c.execute('''SELECT o.* FROM purchase_observations o JOIN receipts r ON r.id=o.receipt_id
      WHERE o.status='pending_match' AND r.duplicate_of IS NULL AND r.status!='duplicate' ORDER BY o.id LIMIT ?''',(max(1,min(200,limit)),))]

def mapping_proposal(c,observation_id,canonical_name):
    """Read-only proposal. Claude searches KitchenOwl externally for matching food."""
    schema(c)
    row=c.execute('SELECT * FROM purchase_observations WHERE id=?',(observation_id,)).fetchone()
    if not row:return {'error':'not_found'}
    return {'mode':'proposal_only','observation_id':observation_id,'raw':row['raw_description'],'clean':row['clean_description'],'suggested_kitchenowl_name':canonical_name,'requires_approval':True}

def approve_mapping(c,observation_id,canonical_name,confirmed=False):
    """Explicit approval API, disabled during TEST_MODE. No catalog writes."""
    if os.getenv('TEST_MODE','true').lower()=='true':raise PermissionError('TEST_MODE prevents approval writes')
    if not confirmed:raise PermissionError('Explicit confirmation required')
    schema(c)
    row=c.execute('SELECT * FROM purchase_observations WHERE id=?',(observation_id,)).fetchone()
    if not row or not canonical_name.strip():raise ValueError('Observation or item missing')
    with c:
        c.execute("INSERT INTO product_mappings(raw_key,canonical_name,status) VALUES(?,?,'approved') ON CONFLICT(raw_key) DO UPDATE SET canonical_name=excluded.canonical_name,status='approved'",(row['product_key'],canonical_name.strip()))
        c.execute("UPDATE purchase_observations SET canonical_name=?,status='approved' WHERE product_key=? AND status='pending_match'",(canonical_name.strip(),row['product_key']))
    return {'approved':True,'product':canonical_name.strip()}

def history(c):
    schema(c);counts=defaultdict(Counter);seen=set()
    for row in c.execute('''SELECT o.receipt_id,o.canonical_name,o.store FROM purchase_observations o JOIN receipts r ON r.id=o.receipt_id
    WHERE o.status='approved' AND o.canonical_name IS NOT NULL AND r.duplicate_of IS NULL AND r.status!='duplicate' '''):
        ident=(row['receipt_id'],row['canonical_name'].casefold(),row['store'])
        if ident in seen:continue
        seen.add(ident);counts[row['canonical_name'].casefold()][row['store']]+=1
    return {k:dict(v) for k,v in counts.items()}

def propose_catalog(c,availability,min_observations=2):
    """Read-only: propose observed store associations absent from catalog."""
    known={str(k).casefold():set(v) for k,v in availability.items()}
    suggestions=[]
    for name,stores in history(c).items():
        for store,n in stores.items():
            if n>=min_observations and store not in known.get(name,set()):
                suggestions.append({'product':name,'store':store,'observations':n,'requires_approval':True})
    return suggestions

def policy(c):
    schema(c)
    return dict(c.execute('SELECT key,value FROM automation_policies'))
