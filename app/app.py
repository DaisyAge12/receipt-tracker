import os,hmac,hashlib
from pathlib import Path
from fastapi import FastAPI,UploadFile,File,Form,Header,HTTPException
from common import db,utcnow
api=FastAPI(title='Receipt Tracker v0.4')
MAX=12*1024*1024
@api.get('/health')
def health():return {'ok':True,'version':'0.4','test_mode':True}
@api.post('/receipts')
async def upload(text:str=Form(''),file:UploadFile|None=File(None),x_upload_token:str=Header(default='')):
 secret=os.getenv('UPLOAD_TOKEN','')
 if not secret or secret.startswith('REPLACE_') or not hmac.compare_digest(x_upload_token,secret):raise HTTPException(401,'Unauthorized')
 if not text.strip() and file is None:raise HTTPException(400,'Provide text or file')
 if len(text)>100000:raise HTTPException(413,'Text too long')
 data=b'';ext=None
 if file:
  data=await file.read(MAX+1)
  if len(data)>MAX:raise HTTPException(413,'File too large')
  if data.startswith(b'%PDF-'):ext='.pdf'
  elif data.startswith(b'\xff\xd8\xff'):ext='.jpg'
  elif data.startswith(b'\x89PNG\r\n\x1a\n'):ext='.png'
  else:raise HTTPException(415,'Unsupported file')
 fingerprint=hashlib.sha256(data if data else text.strip().encode()).hexdigest()
 c=db()
 try:
  old=c.execute('SELECT id,status FROM receipts WHERE fingerprint=?',(fingerprint,)).fetchone()
  if old:return {'id':old['id'],'status':old['status'],'duplicate':True,'duplicate_of':old['id']}
  with c:
   cur=c.execute('INSERT INTO receipts(fingerprint,text,status,created_at) VALUES(?,?,?,?)',(fingerprint,'','pending',utcnow()))
   rid=cur.lastrowid
   if ext:
    target=Path('/data/uploads');target.mkdir(parents=True,exist_ok=True)
    (target/f'{rid}{ext}').write_bytes(data)
   elif text:
    # Original text will be sanitized by the worker before storage.
    c.execute('UPDATE receipts SET text=? WHERE id=?',(text,rid))
  return {'id':rid,'status':'pending','duplicate':False}
 finally:c.close()
@api.get('/receipts/{rid}/status')
def status(rid:int,x_upload_token:str=Header(default='')):
 secret=os.getenv('UPLOAD_TOKEN','')
 if not secret or not hmac.compare_digest(x_upload_token,secret):raise HTTPException(401,'Unauthorized')
 c=db();row=c.execute('SELECT id,status,error,duplicate_of FROM receipts WHERE id=?',(rid,)).fetchone();c.close()
 if not row:raise HTTPException(404,'Not found')
 return dict(row)
