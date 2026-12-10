import re,datetime
from collections import defaultdict
from common import norm
STORES=[('Pavi/Pama',r'PAMA|PAVI'),('Eurospin',r'EUROSPIN'),('Lidl',r'LIDL'),('Smart - Birkirkara',r'SMART'),("Carter's - Tarxien",r'CARTER'),('Wenzhou - Gzira',r'WENZHOU')]
MONEY=r'\d{1,4}[,.]\d{2}'
BAD=re.compile(r'\b(?:BCRS|DEPOSIT|SHOPPING BAG|PAVI/PAMA SHOPPING BAG|TAX|VAT|AMOUNT|TOTAL|POINTS|CARD|REGISTER|OPERATOR|TRANSACTION|BOV|REFUNDABLE|DATE|TIME|TEL|THANK YOU)\b',re.I)
MULT=re.compile(r'(?P<qty>\d+)\s*[x×]\s*(?P<unit>\d+[,.]\d{2})\s*(?:EUR)?',re.I)
def cents(s):return round(float(s.replace(',','.'))*100)
def store_of(text):
 head='\n'.join(text.splitlines()[:20]).upper()
 for name,pat in STORES:
  if re.search(pat,head):return name
 return 'Unknown'
def metadata(text):
 date=None;tx=None
 m=re.search(r'\b([0-3]\d)[-/.]([01]\d)[-/.](20\d\d)\b',text)
 if m:
  try:date=datetime.date(int(m[3]),int(m[2]),int(m[1])).isoformat()
  except ValueError:pass
 m=re.search(r'Transaction\s*Id\s*:?\s*(\d{6,16})',text,re.I)
 if m:tx=m[1]
 return date,tx
def parse(text,layout_rows=None):
 store=store_of(text);date,tx=metadata(text)
 lines=[s.strip() for s in text.splitlines() if s.strip()]
 total=None
 for i,s in enumerate(lines):
  if re.search(r'\b(?:AMOUNT\s*EUR|GRAND\s*TOTAL|TOTAL\s*EUR)\b',s,re.I):
   m=re.search(r'('+MONEY+r')\s*$',s)
   if not m and i+1<len(lines):m=re.search(r'^('+MONEY+r')\s*$',lines[i+1])
   if m:total=cents(m[1]);break
 # Layout-aware rows preferred only when they produce meaningful product rows.
 candidates=layout_rows if layout_rows else lines
 items=[]; bags=[]; pending_mult=None
 for i,s in enumerate(candidates):
  s=re.sub(r'^[*#\s]+','',s).strip()
  if not s:continue
  mul=MULT.search(s)
  if mul and (len(s)<35 or not re.search('[A-Za-z]{3,}',s.replace('EUR',''))):
   pending_mult=(int(mul['qty']),cents(mul['unit']));continue
  m=re.match(r'^(.{3,}?)\s+('+MONEY+r')\s*[A-Z]?$',s,re.I)
  if not m:continue
  name=m[1].strip(' *#-')
  if not re.search('[A-Za-z]{3}',name):continue
  if re.search(r'\bSHOPPING BAG\b',name,re.I):
   bags.append(cents(m[2]));continue
  if BAD.search(name):continue
  amount=cents(m[2]);qty=1;unit=amount
  if pending_mult:
   q,u=pending_mult
   if abs(q*u-amount)<=2:qty=q;unit=u
   pending_mult=None
  items.append({'description':name,'quantity':qty,'unit_price':unit,'line_total':amount,'source_line':s,'kind':'product','price_source':'observed'})
 # When a column is split, OCR rows may still fail. Never invent missing prices.
 merged={}
 for item in items:
  key=(norm(item['description']),item['unit_price'])
  if key in merged:
   merged[key]['quantity']+=item['quantity'];merged[key]['line_total']+=item['line_total']
  else:merged[key]=item.copy()
 items=list(merged.values())
 # Some OCR layouts put deposits on separate lines. Sum known deposits only if explicit.
 deposits=[]
 for s in candidates:
  if re.search(r'BCRS|REFUNDABLE DEPOSIT',s,re.I):
   m=re.search(r'('+MONEY+r')\s*[A-Z]?$',s)
   if m:deposits.append(cents(m[1]))
 known=sum(x['line_total'] for x in items)+sum(deposits)+sum(bags)
 gap=None if total is None else total-known
 return {'store':store,'purchase_datetime':date,'transaction_id':tx,'total':total,'items':items,'deposits':deposits,'bags':bags,'reconciliation_gap':gap}
