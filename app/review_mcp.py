"""Read-only FastMCP endpoint. Do not expose publicly without authentication."""
import logging
from fastmcp import FastMCP
from common import db,catalog
from history import history_from_db
from optimizer import optimize_shopping_list as calculate
from habits_v08 import pending, mapping_proposal, propose_catalog, policy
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

@mcp.tool()
def get_unmatched_products(limit:int=50)->list[dict]:
    """Review queue. Claude should search KitchenOwl foods before suggesting a match."""
    c=db()
    try:return pending(c,limit)
    finally:c.close()

@mcp.tool()
def suggest_product_match(observation_id:int,kitchenowl_item_name:str)->dict:
    """Proposal only. Does not approve or create a KitchenOwl food."""
    c=db()
    try:return mapping_proposal(c,observation_id,kitchenowl_item_name)
    finally:c.close()

@mcp.tool()
def get_shopping_history()->dict:
    """Only explicitly approved observations, deduplicated by receipt."""
    c=db()
    try:return history_from_db(c)
    finally:c.close()

@mcp.tool()
def get_catalog_update_proposals(min_observations:int=2)->list[dict]:
    """Propose observed store availability; never edits catalog.md."""
    cat=catalog();availability={v['name']:v['stores'] for v in cat.values()}
    c=db()
    try:return propose_catalog(c,availability,max(2,min_observations))
    finally:c.close()

@mcp.tool()
def get_automation_policy()->dict:
    """Read future automation configuration; catalog updates remain approval-only."""
    c=db()
    try:return policy(c)
    finally:c.close()


from approval_workflow import propose as preview_identity, approve as approve_identity, ignore as ignore_identity

@mcp.tool()
def preview_product_mapping(observation_id:int,kitchenowl_item_name:str)->dict:
    """Read-only preview. Claude must first search KitchenOwl and confirm exact food name."""
    c=db()
    try:return preview_identity(c,observation_id,kitchenowl_item_name)
    finally:c.close()

@mcp.tool()
def approve_product_mapping(observation_id:int,kitchenowl_item_name:str,confirmed:bool=False)->dict:
    """Persist a user-confirmed KitchenOwl mapping. Blocked in TEST_MODE."""
    c=db()
    try:return approve_identity(c,observation_id,kitchenowl_item_name,confirmed)
    finally:c.close()

@mcp.tool()
def ignore_product_observation(observation_id:int,confirmed:bool=False)->dict:
    """Ignore a user-confirmed unmatched observation. Blocked in TEST_MODE."""
    c=db()
    try:return ignore_identity(c,observation_id,confirmed)
    finally:c.close()

if __name__=='__main__':
    import os
    logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO'),format='%(asctime)s %(levelname)s %(name)s %(message)s')
    mcp.run(transport='http',host='0.0.0.0',port=int(os.getenv('MCP_PORT','8090')),path='/mcp')
