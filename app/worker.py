"""v0.3 worker: backward-compatible SQLite schema and MCP API."""
import logging
import time
from common import db, catalog, extract, norm
from ocr import extract_file, quality

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
log = logging.getLogger('receipt.worker')

while True:
    c = db()
    try:
        for r in c.execute("SELECT * FROM receipts WHERE status='pending' LIMIT 10").fetchall():
            rid = r['id']
            try:
                cat = catalog()
                text = r['text'] or extract_file(rid)
                if not text.strip():
                    with c:
                        c.execute("UPDATE receipts SET text=?,status='ocr_failed',error=? WHERE id=?",(text,'OCR produced no text',rid))
                    log.warning('receipt=%s status=ocr_failed no_text',rid)
                    continue
                store,total,products = extract(text)
                score = quality(text)
                # Do not call this processed if no products, unknown store or missing total.
                status = 'processed' if store != 'Unknown' and total is not None and products and score >= 50 else 'needs_review'
                aliases = {norm(x['description']):x['item'] for x in c.execute('SELECT * FROM aliases')}
                with c:
                    for raw,price in products:
                        entry = cat.get(norm(raw))
                        name = entry['name'] if entry else aliases.get(norm(raw))
                        c.execute('INSERT INTO items(receipt_id,description,price,match) VALUES(?,?,?,?)',(rid,raw,price,name))
                        if not name or store not in cat.get(norm(name),{}).get('stores',[]):
                            c.execute('INSERT INTO suggestions(receipt_id,description,store,match) VALUES(?,?,?,?)',(rid,raw,store,name))
                    c.execute('UPDATE receipts SET text=?,store=?,total=?,status=?,error=? WHERE id=?',
                              (text,store,total,status,None if status=='processed' else 'OCR or receipt parsing requires review',rid))
                log.info('receipt=%s status=%s store=%s items=%s total_cents=%s ocr_score=%s',rid,status,store,len(products),total,score)
            except Exception as exc:
                with c:
                    c.execute("UPDATE receipts SET status='error',error=? WHERE id=?",(str(exc)[:400],rid))
                log.exception('receipt=%s status=error',rid)
    finally:
        c.close()
    time.sleep(5)
