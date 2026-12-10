"""Controlled product identity approval. Quantity does not weight store preference."""
import os, logging
log=logging.getLogger('receipt.approvals')

def ensure(c):
    c.execute('''CREATE TABLE IF NOT EXISTS product_mappings(id INTEGER PRIMARY KEY,raw_key TEXT UNIQUE NOT NULL,canonical_name TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'approved',approved_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS catalog_change_log(id INTEGER PRIMARY KEY,proposal_id INTEGER,product_name TEXT NOT NULL,store TEXT NOT NULL,decision TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')

def propose(c, observation_id, canonical_name):
    row=c.execute('SELECT id,clean_description,product_key,store,status FROM purchase_observations WHERE id=?',(observation_id,)).fetchone()
    if not row:return {'error':'not_found'}
    if not canonical_name or not canonical_name.strip():return {'error':'canonical_name_required'}
    return {'mode':'proposal_only','observation_id':observation_id,'receipt_description':row['clean_description'],'kitchenowl_item':canonical_name.strip(),'store':row['store'],'requires_confirmation':True}

def approve(c,observation_id,canonical_name,confirmed=False):
    """Requires explicit confirmation AND TEST_MODE=false. Does not edit catalog or KitchenOwl."""
    if os.getenv('TEST_MODE','true').lower()!='false':raise PermissionError('TEST_MODE prevents writes')
    if confirmed is not True:raise PermissionError('Explicit confirmation required')
    if not canonical_name or not canonical_name.strip():raise ValueError('KitchenOwl item name required')
    ensure(c)
    row=c.execute('SELECT product_key,clean_description FROM purchase_observations WHERE id=?',(observation_id,)).fetchone()
    if row is None:raise ValueError('Observation not found')
    key=row['product_key'];name=canonical_name.strip()
    with c:
        existing=c.execute("SELECT canonical_name FROM product_mappings WHERE raw_key=? AND status='approved'",(key,)).fetchone()
        if existing and existing['canonical_name']!=name:
            raise ValueError('Mapping conflict: existing approval must be explicitly reviewed')
        c.execute("INSERT OR IGNORE INTO product_mappings(raw_key,canonical_name,status) VALUES(?,?,'approved')",(key,name))
        # Reuse mapping for pending observations of the same normalized product.
        updated=c.execute("UPDATE purchase_observations SET canonical_name=?,status='approved' WHERE product_key=? AND status='pending_match'",(name,key)).rowcount
    log.info('mapping=approved raw_key=%s canonical=%s observations=%s',key,name,updated)
    return {'approved':True,'canonical_name':name,'observations_updated':updated,'catalog_changed':False}

def ignore(c,observation_id,confirmed=False):
    if os.getenv('TEST_MODE','true').lower()!='false':raise PermissionError('TEST_MODE prevents writes')
    if confirmed is not True:raise PermissionError('Explicit confirmation required')
    with c:n=c.execute("UPDATE purchase_observations SET status='ignored' WHERE id=? AND status='pending_match'",(observation_id,)).rowcount
    return {'ignored':bool(n)}
