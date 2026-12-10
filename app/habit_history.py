"""Safe, independent history table. Approval is explicit, never inferred from OCR."""
import logging
from collections import defaultdict, Counter
from product_identity import clean_description
log = logging.getLogger('receipt.habit_history')

def ensure_schema(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS habit_observations (
      receipt_id INTEGER NOT NULL,
      product_name TEXT NOT NULL,
      store TEXT NOT NULL,
      raw_description TEXT NOT NULL,
      clean_description TEXT NOT NULL,
      approval TEXT NOT NULL DEFAULT 'pending',
      PRIMARY KEY(receipt_id, product_name)
    )''')
    conn.commit()

def stage_receipt(conn, receipt_id, store, parsed, catalog, aliases=None):
    """Stage only confirmed catalog/alias matches; don't train on them until approval.
    Receipts without totals may still be staged. No KitchenOwl mutations.
    """
    from product_identity import resolve_product
    ensure_schema(conn)
    if not store or store == 'Unknown':
        log.info('receipt=%s habits=skipped reason=unknown_store', receipt_id)
        return 0
    count=0
    for item in parsed.get('items', []):
        if item.get('kind', 'product') != 'product':
            continue
        raw=str(item.get('description') or '')
        clean, match=resolve_product(raw,catalog,aliases)
        if not match:
            log.info('receipt=%s habits=pending_match raw=%r clean=%r',receipt_id,raw,clean)
            continue
        conn.execute('''INSERT OR IGNORE INTO habit_observations
          (receipt_id,product_name,store,raw_description,clean_description,approval)
          VALUES(?,?,?,?,?,'pending')''',(receipt_id,match,store,raw,clean))
        count+=1
    conn.commit()
    log.info('receipt=%s habits=staged candidates=%s store=%s',receipt_id,count,store)
    return count

def approve_observation(conn, receipt_id, product_name):
    """Call only after explicit user approval; never from receipt worker."""
    ensure_schema(conn)
    with conn:
        n=conn.execute("UPDATE habit_observations SET approval='approved' WHERE receipt_id=? AND product_name=? AND approval='pending'",(receipt_id,product_name)).rowcount
    return bool(n)

def history_from_approved(conn):
    ensure_schema(conn)
    rows=conn.execute('''SELECT o.product_name,o.store,o.receipt_id FROM habit_observations o
       JOIN receipts r ON r.id=o.receipt_id
       WHERE o.approval='approved' AND r.duplicate_of IS NULL
       AND r.status != 'duplicate' AND r.store=o.store''')
    counts=defaultdict(Counter)
    for name,store,_ in rows:
        counts[name.casefold()][store]+=1
    return {name:dict(stores) for name,stores in counts.items()}

def pending_observations(conn):
    ensure_schema(conn)
    return [dict(r) for r in conn.execute("SELECT * FROM habit_observations WHERE approval='pending' ORDER BY receipt_id,product_name")]
