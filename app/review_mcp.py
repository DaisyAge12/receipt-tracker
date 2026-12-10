from fastmcp import FastMCP
from common import db
mcp=FastMCP('Receipt Review (TEST MODE)')
@mcp.tool
def list_receipts(limit:int=25)->list[dict]:
 """Read receipt history and statuses, including purchase date and duplicate relationships."""
 c=db();r=[dict(x) for x in c.execute('SELECT id,store,total,status,error,created_at,purchase_datetime,transaction_id,duplicate_of,ocr_score,review_reason FROM receipts ORDER BY id DESC LIMIT ?',(max(1,min(limit,100)),))];c.close();return r
@mcp.tool
def get_receipt(receipt_id:int)->dict:
 """Read redacted OCR text and parsed purchase lines. No writes are permitted."""
 c=db();r=c.execute('SELECT id,text,store,total,status,error,created_at,purchase_datetime,transaction_id,duplicate_of,ocr_score,review_reason FROM receipts WHERE id=?',(receipt_id,)).fetchone();items=[dict(x) for x in c.execute('SELECT description,price,match,quantity,unit_price,source_line,confidence,kind,price_source FROM items WHERE receipt_id=?',(receipt_id,))];c.close();return {'receipt':dict(r) if r else None,'items':items}
@mcp.tool
def list_suggestions()->list[dict]:
 """Read-only list of informational suggestions. Testing mode prevents decisions or catalog writes."""
 c=db();r=[dict(x) for x in c.execute("SELECT * FROM suggestions WHERE status='pending' ORDER BY id")];c.close();return r
@mcp.tool
def decide_suggestion(suggestion_id:int,decision:str,approved_item:str='')->dict:
 """Disabled during testing; cannot approve, reject, or write anything."""
 return {'error':'TEST_MODE: suggestion decisions disabled; no data changed'}
if __name__=='__main__':mcp.run(transport='http',host='0.0.0.0',port=8090)
