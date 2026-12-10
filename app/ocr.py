import logging,re
from pathlib import Path
from io import BytesIO
import pymupdf,pytesseract
from pytesseract import Output
from PIL import Image,ImageOps,ImageEnhance,ImageFilter
log=logging.getLogger('receipt.ocr')
def quality(text):
 lines=[x.strip() for x in text.splitlines() if x.strip()]
 if not lines:return -100
 score=0
 if re.search(r'PAMA|PAVI|LIDL|EUROSPIN|SMART|CARTER|WENZHOU',text[:1000],re.I):score+=30
 if re.search(r'AMOUNT\s*EUR|GRAND TOTAL|TOTAL\s*EUR',text,re.I):score+=25
 score+=min(15,len(re.findall(r'\d+[,.]\d{2}',text)))*4
 score+=min(20,sum(bool(re.search(r'[A-Za-z]{3}',s)) for s in lines))
 score-=2*sum(bool(re.search(r'[{}|~]',s)) for s in lines)
 return score
def rows_from_data(image,psm):
 data=pytesseract.image_to_data(image,lang='eng',config=f'--psm {psm}',output_type=Output.DICT,timeout=30)
 words=[]
 for i,t in enumerate(data['text']):
  if not t.strip():continue
  try:conf=float(data['conf'][i])
  except ValueError:continue
  if conf<15:continue
  words.append((data['top'][i]+data['height'][i]/2,data['left'][i],data['height'][i],t.strip()))
 words.sort();groups=[]
 for w in words:
  if groups and abs(w[0]-groups[-1][0][0])<=max(8,w[2]*0.55):groups[-1].append(w)
  else:groups.append([w])
 return [' '.join(w[3] for w in sorted(group,key=lambda x:x[1])) for group in groups]
def ocr_image(image,page):
 image=ImageOps.exif_transpose(image).convert('RGB');image.thumbnail((2200,5500))
 gray=ImageOps.grayscale(image)
 variants=[('gray',gray),('contrast',ImageEnhance.Contrast(ImageOps.autocontrast(gray)).enhance(1.6).filter(ImageFilter.MedianFilter(3)))]
 candidates=[]
 for variant,img in variants:
  for psm in (4,6,11):
   try:
    rows=rows_from_data(img,psm)
    text='\n'.join(rows);score=quality(text)
    candidates.append((score,text,rows))
    log.info('page=%s variant=%s psm=%s score=%s rows=%s',page,variant,psm,score,len(rows))
    if score>=100:break
   except RuntimeError as e:log.warning('page=%s psm=%s failed=%s',page,psm,e)
  if candidates and max(c[0] for c in candidates)>=100:break
 if not candidates:raise ValueError('All OCR attempts failed')
 return max(candidates,key=lambda x:x[0])
def extract_file(rid):
 paths=[p for p in Path('/data/uploads').glob(f'{rid}.*') if p.suffix.lower() in ('.pdf','.jpg','.png')]
 if not paths:raise FileNotFoundError('Uploaded receipt file missing')
 p=paths[0];results=[];allrows=[]
 if p.suffix.lower()=='.pdf':
  with pymupdf.open(p) as doc:
   if doc.page_count>5:raise ValueError('PDF exceeds five-page limit')
   for idx,page in enumerate(doc):
    native=page.get_text('text')
    if quality(native)>=100:results.append(native);allrows+=native.splitlines();continue
    pix=page.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False)
    with Image.open(BytesIO(pix.tobytes('png'))) as image:score,text,rows=ocr_image(image,idx+1)
    if quality(native)>score:text=native;rows=native.splitlines()
    results.append(text);allrows+=rows
 else:
  with Image.open(p) as image:score,text,rows=ocr_image(image,1)
  results.append(text);allrows+=rows
 return '\n'.join(results),allrows
