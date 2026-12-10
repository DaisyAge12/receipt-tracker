import logging,time,os
from common import db,catalog,norm,redact
from parser import parse
from ocr import extract_file,quality
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
log=logging.getLogger('receipt.worker')
if os.getenv('TEST_MODE','true').lower()!='true':raise RuntimeError('v0.4 supports TEST_MODE=true only')
while True:
 c=db()
 try:
  rows=c.execute("SELECT * FROM receipts WHERE status='pending' ORDER BY id LIMIT 10").fetchall()
  for r in rows:
   rid=r['id']
   try:
    with c:c.execute("UPDATE receipts SET status='processing' WHERE id=? AND status='pending'",(rid,))
    cat=catalog()
    if r['text'] and r['text'].strip():text=r['text'];layout=None
    else:text,layout=extract_file(rid)
    if not text.strip():
     with c:c.execute("UPDATE receipts SET text='',status='needs_rescan',error='No OCR text' WHERE id=?",(rid,))
     continue
    parsed=parse(text,layout)
    # Layout OCR may reorder totals; compare plain-text extraction as fallback.
    if layout:
     alternate=parse(text)
     if len(alternate['items'])>len(parsed['items']):parsed['items']=alternate['items']
     if parsed['total'] is None:parsed['total']=alternate['total']
     if parsed['store']=='Unknown':parsed['store']=alternate['store']
     parsed['reconciliation_gap']=None if parsed['total'] is None else parsed['total']-sum(x['line_total'] for x in parsed['items'])-sum(parsed.get('deposits',[]))-sum(parsed.get('bags',[]))
    score=quality(text)
    status='partial'
    if parsed['store']=='Unknown' or parsed['total'] is None or not parsed['items'] or score<40:status='needs_rescan'
    elif parsed['reconciliation_gap'] is not None and abs(parsed['reconciliation_gap'])<=2:status='processed'
    # Do not infer missing product price from the difference.
    reason=None if status=='processed' else f"review: score={score}; items={len(parsed['items'])}; gap={parsed['reconciliation_gap']}"
    duplicate=None
    if parsed['transaction_id'] and parsed['purchase_datetime'] and parsed['store']!='Unknown':
     prior=c.execute('SELECT id FROM receipts WHERE id<>? AND store=? AND purchase_datetime=? AND transaction_id=? AND status NOT IN (\'duplicate\',\'error\') ORDER BY id LIMIT 1',(rid,parsed['store'],parsed['purchase_datetime'],parsed['transaction_id'])).fetchone()
     if prior:duplicate=prior['id'];status='duplicate';reason=f'duplicate of receipt #{duplicate}'
    aliases={norm(x['description']):x['item'] for x in c.execute('SELECT * FROM aliases')}
    with c:
     c.execute('DELETE FROM items WHERE receipt_id=?',(rid,))
     c.execute("DELETE FROM suggestions WHERE receipt_id=? AND status='pending'",(rid,))
     if not duplicate:
      for item in parsed['items']:
       key=norm(item['description']);entry=cat.get(key);match=entry['name'] if entry else aliases.get(key)
       c.execute('INSERT INTO items(receipt_id,description,price,match,quantity,unit_price,source_line,confidence,kind,price_source) VALUES(?,?,?,?,?,?,?,?,?,?)',(rid,item['description'],item['line_total'],match,item['quantity'],item['unit_price'],item['source_line'],score,'product',item['price_source']))
       if not match or parsed['store'] not in cat.get(norm(match),{}).get('stores',[]):
        # A rejected store+description is remembered across receipts; suggestions are informational.
        rejected=c.execute("SELECT 1 FROM suggestions WHERE store=? AND description=? AND status='rejected' LIMIT 1",(parsed['store'],item['description'])).fetchone()
        if not rejected:
         c.execute('INSERT INTO suggestions(receipt_id,description,store,match,status) VALUES(?,?,?,?,?)',(rid,item['description'],parsed['store'],match,'pending'))
     c.execute('UPDATE receipts SET text=?,store=?,total=?,status=?,error=?,purchase_datetime=?,transaction_id=?,duplicate_of=?,ocr_score=?,review_reason=? WHERE id=?',(redact(text),parsed['store'],parsed['total'],status,reason,parsed['purchase_datetime'],parsed['transaction_id'],duplicate,score,reason,rid))
    log.info('receipt=%s status=%s store=%s items=%s total=%s gap=%s duplicate_of=%s',rid,status,parsed['store'],len(parsed['items']),parsed['total'],parsed['reconciliation_gap'],duplicate)
   except Exception as e:
    with c:c.execute("UPDATE receipts SET status='error',error=? WHERE id=?",(str(e)[:400],rid))
    log.exception('receipt=%s status=error',rid)
 finally:c.close()
 time.sleep(5)
