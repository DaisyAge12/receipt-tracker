import os,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
class IntegrationTests(unittest.TestCase):
 def test_receipt_worker_and_optimizer(self):
  with tempfile.TemporaryDirectory() as tmp:
   import common,worker,history,optimizer
   with patch.object(common,'DATA',Path(tmp)),patch.dict(os.environ,{'CATALOG_PATH':str(Path(tmp)/'catalog.md')}):
    Path(tmp,'catalog.md').write_text('## Lidl\n- Milk\n## Eurospin\n- Pasta\n- Milk\n')
    c=common.db()
    with c:
     rid=c.execute("INSERT INTO receipts(text,status) VALUES(?,'pending')",('LIDL\nMilk 1.00\nTOTAL EUR 1.00',)).lastrowid
    row=c.execute('SELECT * FROM receipts WHERE id=?',(rid,)).fetchone()
    with patch.object(worker,'quality',return_value=90):worker.process(c,row,common.catalog())
    status=c.execute('SELECT status FROM receipts WHERE id=?',(rid,)).fetchone()[0]
    self.assertIn(status,('processed','partial','needs_rescan'))
    # Worker must never modify catalog.
    self.assertEqual(Path(tmp,'catalog.md').read_text(),'## Lidl\n- Milk\n## Eurospin\n- Pasta\n- Milk\n')
    counts=history.history_from_db(c)
    result=optimizer.optimize_shopping_list(['Milk','Pasta'],counts,{'Milk':['Lidl','Eurospin'],'Pasta':['Eurospin']})
    self.assertEqual(result['mode'],'proposal_only')
    c.close()
if __name__=='__main__':unittest.main()
