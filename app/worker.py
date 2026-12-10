import logging, time, os
from habit_learning import reliable_candidates, habit_summary
from common import db, catalog, norm, redact
from parser import parse, decide_status, pick_best, gap_of
from ocr import extract_file, quality
from habit_history import stage_receipt
from product_identity import clean_description
from habits_v08 import schema as habit_schema, fingerprint, duplicate_for, stage as stage_habits

logging.basicConfig(level=getattr(logging, os.getenv('LOG_LEVEL', 'INFO').upper(), logging.INFO), format='%(asctime)s %(levelname)s %(name)s %(message)s', force=True)
log = logging.getLogger('receipt.worker')
RANK = {'processed': 3, 'partial': 2, 'needs_rescan': 1}
CONF = {'observed': 0.9, 'ocr_corrected': 0.7, 'column_paired': 0.5}


def process(c, r, cat):
    rid = r['id']
    started = time.monotonic()
    log.info('receipt=%s stage=start status=pending', rid)
    with c:
        c.execute("UPDATE receipts SET status='processing' WHERE id=? AND status='pending'", (rid,))
    if r['text'] and r['text'].strip():
        text = r['text']; layout = None
        log.info('receipt=%s stage=input source=provided_text chars=%s', rid, len(text))
    else:
        log.info('receipt=%s stage=ocr status=started', rid)
        text, layout = extract_file(rid)
        log.info('receipt=%s stage=ocr status=complete chars=%s layout=%s', rid, len(text), bool(layout))
    if not text.strip():
        with c:
            c.execute("UPDATE receipts SET text='',status='needs_rescan',error='No OCR text',review_reason='No OCR text' WHERE id=?", (rid,))
        log.warning('receipt=%s stage=ocr status=unreadable elapsed_s=%.2f', rid, time.monotonic()-started)
        return

    log.info('receipt=%s stage=parse status=started', rid)
    parsed = parse(text, layout)
    if layout:
        alt = parse(text)
        other = alt if pick_best(parsed, alt) is alt else parsed
        parsed = pick_best(parsed, alt)
        if parsed['store'] == 'Unknown':
            parsed['store'] = other['store']
        if parsed['total'] is None and other['total'] is not None:
            parsed['total'] = other['total']
            parsed['reconciliation_gap'] = gap_of(parsed['total'], parsed['items'], parsed['deposits'], parsed['bags'])

    log.info('receipt=%s stage=parse status=complete store=%s candidates=%s', rid, parsed['store'], len(parsed['items']))
    score = quality(text)
    status = decide_status(parsed, score)
    store = parsed['store']
    reason = None
    if status != 'processed':
        reason = f"review: score={score}; items={len(parsed['items'])}; gap={parsed['reconciliation_gap']}"
        if parsed['warnings']:
            reason += '; ' + ' | '.join(parsed['warnings'])[:300]

    habit_schema(c)
    fp = fingerprint(text, parsed)
    # Duplicate handling: prefer transaction identifiers, then identical OCR fingerprint.
    # Fingerprint matching is deliberately exact to avoid merging separate purchases.
    # Duplicate scans do not create learning observations.
    # Duplicate handling: the better scan of the same transaction wins; ties keep the first.
    duplicate = None; superseded = None
    if parsed['transaction_id'] and parsed['purchase_datetime'] and store != 'Unknown':
        prior = c.execute("SELECT id,status FROM receipts WHERE id<>? AND store=? AND purchase_datetime=? AND transaction_id=? "
                          "AND status IN ('processed','partial','needs_rescan') ORDER BY id LIMIT 1",
                          (rid, store, parsed['purchase_datetime'], parsed['transaction_id'])).fetchone()
        if prior:
            if RANK[status] > RANK[prior['status']]:
                superseded = prior['id']
            else:
                duplicate = prior['id']; status = 'duplicate'; reason = f'duplicate of receipt #{duplicate}'

    if duplicate is None and superseded is None:
        duplicate = duplicate_for(c, fp, rid)
        if duplicate is not None:
            status='duplicate'; reason=f'duplicate fingerprint of receipt #{duplicate}'
    aliases = {norm(x['description']): x['item'] for x in c.execute('SELECT * FROM aliases')}
    if not duplicate:
        stage_habits(c, rid, store, parsed, aliases)
    known_names = {k: v['name'] for k, v in cat.items()}
    habit_summary(rid, store, reliable_candidates(parsed, known_names, aliases))
    ins = ('INSERT INTO items(receipt_id,description,price,match,quantity,unit_price,source_line,confidence,kind,price_source) '
           'VALUES(?,?,?,?,?,?,?,?,?,?)')
    log.info('receipt=%s stage=dedup duplicate_of=%s supersedes=%s', rid, duplicate, superseded)
    with c:
        if superseded:
            c.execute("UPDATE receipts SET status='duplicate',duplicate_of=?,review_reason=? WHERE id=?",
                      (rid, f'superseded by better scan #{rid}', superseded))
            c.execute('UPDATE receipts SET duplicate_of=? WHERE duplicate_of=?', (rid, superseded))
            c.execute("DELETE FROM suggestions WHERE receipt_id=? AND status='pending'", (superseded,))
        c.execute('DELETE FROM items WHERE receipt_id=?', (rid,))
        c.execute("DELETE FROM suggestions WHERE receipt_id=? AND status='pending'", (rid,))
        if not duplicate:
            known = {norm(x['description']) for x in c.execute('SELECT description FROM suggestions WHERE store=?', (store,))}
            for item in parsed['items']:
                key = norm(item['description']); entry = cat.get(key); match = entry['name'] if entry else aliases.get(key)
                c.execute(ins, (rid, item['description'], item['line_total'], match, item['quantity'], item['unit_price'],
                                item['source_line'], CONF.get(item['price_source'], 0.5), 'product', item['price_source']))
                in_store = match and store in cat.get(norm(match), {}).get('stores', [])
                # One suggestion per store+product across ALL receipts and ALL statuses (pending/approved/rejected).
                if not in_store and key not in known:
                    c.execute('INSERT INTO suggestions(receipt_id,description,store,match,status) VALUES(?,?,?,?,?)',
                              (rid, clean_description(item['description']), store, match, 'pending'))
                    known.add(key)
            # Deposits and bags are recorded as their own kinds; never matched or suggested.
            for amt in parsed['deposits']:
                c.execute(ins, (rid, 'BCRS deposit', amt, None, 1, amt, None, 0.9, 'deposit', 'observed'))
            for amt in parsed['bags']:
                c.execute(ins, (rid, 'Shopping bag', amt, None, 1, amt, None, 0.9, 'bag', 'observed'))
        if fp:
            c.execute('INSERT OR REPLACE INTO receipt_fingerprints(receipt_id,fingerprint) VALUES(?,?)',(rid,fp))
        c.execute('UPDATE receipts SET text=?,store=?,total=?,status=?,error=?,purchase_datetime=?,transaction_id=?,'
                  'duplicate_of=?,ocr_score=?,review_reason=? WHERE id=?',
                  (redact(text), store, parsed['total'], status, reason, parsed['purchase_datetime'],
                   parsed['transaction_id'], duplicate, score, reason, rid))
    log.info('receipt=%s stage=database status=committed elapsed_s=%.2f', rid, time.monotonic()-started)
    log.info('receipt=%s status=%s store=%s items=%s total=%s gap=%s duplicate_of=%s superseded=%s',
             rid, status, store, len(parsed['items']), parsed['total'], parsed['reconciliation_gap'], duplicate, superseded)


def main():
    if os.getenv('TEST_MODE', 'true').lower() != 'true':
        raise RuntimeError('v0.4 supports TEST_MODE=true only')
    log.info('worker=start test_mode=true poll_seconds=%s log_level=%s', os.getenv('WORKER_POLL_SECONDS','5'), os.getenv('LOG_LEVEL','INFO'))
    c = db()
    with c:  # receipts stuck mid-processing by a container restart go back to the queue
        n = c.execute("UPDATE receipts SET status='pending' WHERE status='processing'").rowcount
    if n:
        log.warning('re-queued %s receipts left in processing', n)
    c.close()
    poll_seconds = max(1, int(os.getenv('WORKER_POLL_SECONDS', '5')))
    heartbeat = max(10, int(os.getenv('WORKER_HEARTBEAT_SECONDS', '60')))
    last_heartbeat = 0
    while True:
        c = db()
        try:
            rows = c.execute("SELECT * FROM receipts WHERE status='pending' ORDER BY id LIMIT 10").fetchall()
            if rows:
                log.info('worker=queue pending_batch=%s', len(rows))
                try:
                    cat = catalog()
                except FileNotFoundError as e:   # transient mount problem: keep receipts pending, don't mark them as errors
                    log.error('%s; will retry', e); rows = []
            if not rows and time.monotonic()-last_heartbeat >= heartbeat:
                counts = dict(c.execute('SELECT status,COUNT(*) FROM receipts GROUP BY status').fetchall())
                log.info('worker=heartbeat queue_status=%s', counts)
                last_heartbeat = time.monotonic()
            for r in rows:
                try:
                    process(c, r, cat)
                except Exception as e:
                    with c:
                        c.execute("UPDATE receipts SET status='error',error=? WHERE id=?", (str(e)[:400], r['id']))
                    log.exception('receipt=%s status=error', r['id'])
        finally:
            c.close()
        time.sleep(poll_seconds)


if __name__ == '__main__':
    main()
