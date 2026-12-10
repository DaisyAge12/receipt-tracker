import os,uuid,logging
from pathlib import Path
from fastapi import FastAPI,UploadFile,File,HTTPException
from common import db
log=logging.getLogger('receipt.api')
app=FastAPI(title='Receipt Tracker',version='0.7.0')
@app.get('/health')
def health():
    c=db()
    try:c.execute('SELECT 1').fetchone()
    finally:c.close()
    return {'status':'ok','test_mode':os.getenv('TEST_MODE','true').lower()=='true'}
@app.post('/receipts')
async def upload_receipt(file:UploadFile=File(...)):
    ext=Path(file.filename or '').suffix.lower()
    if ext not in ('.pdf','.jpg','.jpeg','.png','.webp'):
        raise HTTPException(400,'Supported formats: PDF, JPG, PNG, WEBP')
    folder=Path(os.getenv('DATA_DIR','/data'))/'uploads';folder.mkdir(parents=True,exist_ok=True)
    name=f'{uuid.uuid4().hex}{ext}';path=folder/name
    size=0
    try:
        with path.open('wb') as out:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>20*1024*1024:raise HTTPException(413,'File exceeds 20MB')
                out.write(chunk)
        c=db()
        try:
            with c:rid=c.execute("INSERT INTO receipts(filename,status) VALUES(?,'pending')",(name,)).lastrowid
        finally:c.close()
    except Exception:
        path.unlink(missing_ok=True);raise
    log.info('receipt=%s stage=upload status=queued bytes=%s',rid,size)
    return {'id':rid,'status':'pending'}
@app.get('/receipts/{receipt_id}')
def receipt_status(receipt_id:int):
    c=db()
    try:
        r=c.execute('SELECT id,status,store,error,review_reason,ocr_score FROM receipts WHERE id=?',(receipt_id,)).fetchone()
        if not r:raise HTTPException(404,'Receipt not found')
        return dict(r)
    finally:c.close()
@app.get('/receipts')
def receipts(limit:int=30):
    c=db()
    try:return [dict(x) for x in c.execute('SELECT id,status,store,error,created_at FROM receipts ORDER BY id DESC LIMIT ?', (max(1,min(100,limit)),))]
    finally:c.close()
@app.get('/status')
def status():
    c=db()
    try:return {'counts':{s:n for s,n in c.execute('SELECT status,COUNT(*) FROM receipts GROUP BY status')},'recent':[dict(x) for x in c.execute('SELECT id,status,store,error FROM receipts ORDER BY id DESC LIMIT 10')]}
    finally:c.close()
