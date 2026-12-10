"""CPU OCR of scanned PDFs and photos, using PyMuPDF + Tesseract."""
import os,logging
from pathlib import Path
import pymupdf
from PIL import Image,ImageOps,ImageEnhance
import pytesseract
log=logging.getLogger('receipt.ocr')
def extract_file(receipt_id):
    from common import db
    c=db()
    try:r=c.execute('SELECT filename FROM receipts WHERE id=?',(receipt_id,)).fetchone()
    finally:c.close()
    if not r or not r['filename']:return '',None
    path=Path(os.getenv('DATA_DIR','/data'))/'uploads'/r['filename']
    if not path.is_file():raise FileNotFoundError(f'Missing uploaded receipt {receipt_id}')
    images=[]
    if path.suffix.lower()=='.pdf':
        with pymupdf.open(path) as pdf:
            for page in pdf:
                pix=page.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False)
                images.append(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
    else:
        with Image.open(path) as im:images=[im.convert('RGB').copy()]
    parts=[];layout=[]
    for n,img in enumerate(images,1):
        gray=ImageOps.grayscale(img)
        # Preserve original greyscale, avoiding aggressive thresholding of faded print.
        text=pytesseract.image_to_string(gray,config='--psm 6')
        if not text.strip():text=pytesseract.image_to_string(ImageEnhance.Contrast(gray).enhance(1.6),config='--psm 6')
        parts.append(text)
        log.info('receipt=%s stage=ocr_page page=%s chars=%s',receipt_id,n,len(text))
    return '\n'.join(parts),None

def quality(text):
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    if not lines:return 0
    printable=sum(ch.isalnum() or ch.isspace() or ch in '.,:€-/()' for ch in text)
    return max(0,min(100,round(100*printable/max(1,len(text)))))
