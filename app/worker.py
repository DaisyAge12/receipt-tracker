import time
from common import db, catalog, extract, norm
from ocr import extract_file
while True:
    c=db()
    try:
        for r in c.execute("SELECT * FROM receipts WHERE status='pending' LIMIT 10").fetchall():
            try:
                cat=catalog()
                text=r['text'] or extract_file(r['id'])
                if not text.strip(): raise ValueError('OCR produced no text')
                store,total,products=extract(text)
                aliases={norm(x['description']):x['item'] for x in c.execute('SELECT * FROM aliases')}
                with c:
                    for raw,price in products:
                        entry=cat.get(norm(raw));name=entry['name'] if entry else aliases.get(norm(raw))
                        c.execute('INSERT INTO items(receipt_id,description,price,match) VALUES(?,?,?,?)',(r['id'],raw,price,name))
                        if not name or store not in cat.get(norm(name),{}).get('stores',[]):
                            c.execute('INSERT INTO suggestions(receipt_id,description,store,match) VALUES(?,?,?,?)',(r['id'],raw,store,name))
                    c.execute("UPDATE receipts SET text=?,store=?,total=?,status='processed',error=NULL WHERE id=?",(text,store,total,r['id']))
                print(f"receipt={r['id']} status=processed store={store} items={len(products)} total_cents={total}",flush=True)
            except Exception as e:
                with c:c.execute("UPDATE receipts SET status='error',error=? WHERE id=?",(str(e)[:400],r['id']))
                print(f"receipt={r['id']} status=error reason={e}",flush=True)
    finally:c.close()
    time.sleep(5)
