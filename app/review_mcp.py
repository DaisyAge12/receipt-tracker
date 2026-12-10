"""Read-only FastMCP endpoint. Do not expose publicly without authentication."""
import logging
from fastmcp import FastMCP
from common import db,catalog
from history import history_from_db
from optimizer import optimize_shopping_list as calculate
log=logging.getLogger('receipt.mcp')
mcp=FastMCP('Receipt Tracker')
@mcp.tool()
def receipt_status(receipt_id:int)->dict:
    """Read a receipt's processing state."""
    c=db()
    try:
        r=c.execute('SELECT id,status,store,error,review_reason FROM receipts WHERE id=?',(receipt_id,)).fetchone()
        return dict(r) if r else {'error':'not_found'}
    finally:c.close()
@mcp.tool()
def pending_suggestions(limit:int=50)->list[dict]:
    """Read proposed catalog additions, without approving them."""
    c=db()
    try:return [dict(r) for r in c.execute("SELECT id,receipt_id,description,store,match FROM suggestions WHERE status='pending' ORDER BY id LIMIT ?",(max(1,min(200,limit)),))]
    finally:c.close()
@mcp.tool()
def optimize_shopping_list(ingredients:list[str],existing_lists:dict[str,list[str]]|None=None,preferences:dict[str,str]|None=None)->dict:
    """Suggest catalog-confirmed store assignments; never changes KitchenOwl."""
    cat=catalog();available={v['name']:v['stores'] for v in cat.values()}
    c=db()
    try:history=history_from_db(c)
    finally:c.close()
    result=calculate(ingredients,history,available,existing_lists,preferences)
    log.info('mcp=optimize status=complete items=%s',len(ingredients))
    return result
if __name__=='__main__':
    import os
    logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO'),format='%(asctime)s %(levelname)s %(name)s %(message)s')
    mcp.run(transport='http',host='0.0.0.0',port=int(os.getenv('MCP_PORT','8090')),path='/mcp')
