from fastmcp import FastMCP
from common import db, catalog, norm
mcp=FastMCP('Receipt Review')
@mcp.tool
def list_receipts(limit:int=25)->list[dict]:
    """List receipts, statuses, stores and totals in cents."""
    c=db();r=[dict(x) for x in c.execute('SELECT id,store,total,status,error FROM receipts ORDER BY id DESC LIMIT ?',(max(1,min(limit,100)),))];c.close();return r
@mcp.tool
def get_receipt(receipt_id:int)->dict:
    """Get OCR text and parsed items for one receipt."""
    c=db();r=c.execute('SELECT * FROM receipts WHERE id=?',(receipt_id,)).fetchone();items=[dict(x) for x in c.execute('SELECT description,price,match FROM items WHERE receipt_id=?',(receipt_id,))];c.close();return {'receipt':dict(r) if r else None,'items':items}
@mcp.tool
def list_suggestions()->list[dict]:
    """List pending suggestions; user approval required for catalog edits."""
    c=db();r=[dict(x) for x in c.execute("SELECT * FROM suggestions WHERE status='pending' ORDER BY id")];c.close();return r
@mcp.tool
def decide_suggestion(suggestion_id:int,decision:str,approved_item:str='')->dict:
    """Record user decision only. Does not edit catalog.md. Only invoke after explicit approval."""
    if decision not in ('approve','reject'):return {'error':'Use approve or reject'}
    c=db();r=c.execute('SELECT * FROM suggestions WHERE id=? AND status="pending"',(suggestion_id,)).fetchone()
    if not r:return {'error':'Not pending'}
    if approved_item and decision=='approve':
        cat=catalog();key=norm(approved_item)
        if key not in cat:return {'error':'Item not in catalog; confirm new item separately'}
        with c:c.execute('INSERT OR REPLACE INTO aliases(description,item) VALUES(?,?)',(r['description'],cat[key]['name']))
    with c:c.execute('UPDATE suggestions SET status=? WHERE id=?',('approved' if decision=='approve' else 'rejected',suggestion_id))
    c.close();return {'status':decision,'catalog_edited':False}
if __name__=='__main__':mcp.run(transport='http',host='0.0.0.0',port=8090)
