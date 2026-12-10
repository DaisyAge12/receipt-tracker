"""Conservative historical counts. SQL is read-only, no schema migration."""
from collections import defaultdict,Counter
import logging
log=logging.getLogger('receipt.history')
def history_from_db(conn):
    sql="""SELECT r.id,r.store,i.match FROM receipts r JOIN items i ON i.receipt_id=r.id
    WHERE r.status IN ('processed','partial') AND r.duplicate_of IS NULL
    AND r.store IS NOT NULL AND r.store != 'Unknown'
    AND i.kind='product' AND i.match IS NOT NULL AND TRIM(i.match) != ''
    AND (i.price_source IS NULL OR i.price_source != 'column_paired')"""
    counts=defaultdict(Counter);seen=set()
    for rid,store,name in conn.execute(sql):
        k=str(name).strip().casefold(); identity=(rid,store,k)
        if identity in seen:continue
        seen.add(identity);counts[k][store]+=1
    log.info('history=loaded products=%s observations=%s',len(counts),len(seen))
    return {k:dict(v) for k,v in counts.items()}

# v0.7.1: only explicitly approved observations count toward preferences.
from habit_history import history_from_approved
history_from_db = history_from_approved
