import os, hmac, hashlib
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException
from common import db
api = FastAPI(title='Receipt Inbox')
UPLOADS = Path('/data/uploads'); MAX_BYTES = 12*1024*1024
@api.get('/health')
def health(): return {'ok': True}
@api.post('/receipts')
async def upload(text: str = Form(''), file: UploadFile | None = File(None), x_upload_token: str = Header(default='')):
    secret = os.getenv('UPLOAD_TOKEN','')
    if not secret or secret.startswith('REPLACE_') or not hmac.compare_digest(x_upload_token,secret): raise HTTPException(401,'unauthorized')
    if len(text) > 100000: raise HTTPException(413,'OCR text too long')
    if file is None and not text.strip(): raise HTTPException(400,'Provide file or text')
    data = b''; ext = None
    if file:
        data = await file.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise HTTPException(413,'File exceeds 12 MB')
        if data.startswith(b'%PDF-'): ext='.pdf'
        elif data.startswith(b'\xff\xd8\xff'): ext='.jpg'
        elif data.startswith(b'\x89PNG\r\n\x1a\n'): ext='.png'
        else: raise HTTPException(415,'Only PDF, JPEG, PNG supported')
    fingerprint = hashlib.sha256(data if data else text.strip().encode()).hexdigest()
    c=db()
    try:
        old=c.execute('SELECT id,status FROM receipts WHERE fingerprint=?',(fingerprint,)).fetchone()
        if old: return {'id':old['id'],'status':old['status'],'duplicate':True}
        with c:
            cur=c.execute('INSERT INTO receipts(fingerprint,text,status) VALUES(?,?,?)',(fingerprint,text,'pending'))
            rid=cur.lastrowid
            if ext:
                UPLOADS.mkdir(parents=True,exist_ok=True)
                (UPLOADS/f'{rid}{ext}').write_bytes(data)
        return {'id':rid,'status':'pending','duplicate':False}
    finally: c.close()
