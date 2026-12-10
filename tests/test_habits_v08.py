import sqlite3,os,unittest
from unittest.mock import patch
from habits_v08 import schema,stage,pending,approve_mapping,history,propose_catalog,fingerprint,duplicate_for,policy
class HabitsTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:');self.c.row_factory=sqlite3.Row
  self.c.executescript("CREATE TABLE receipts(id INTEGER PRIMARY KEY, text TEXT, store TEXT,status TEXT,duplicate_of INTEGER); INSERT INTO receipts VALUES(3,'LIDL PLUMCAKE 1.79 x. 3','Lidl','needs_rescan',NULL);")
 def tearDown(self):self.c.close()
 def test_stage_unknown_product(self):
  self.assertEqual(stage(self.c,3,'Lidl',{'items':[{'description':'PLUMCAKE 1.79 x. 3','quantity':3}]}),1)
  row=pending(self.c)[0];self.assertEqual((row['clean_description'],row['quantity']),('PLUMCAKE',3))
  self.assertEqual(history(self.c),{})
 def test_approval_gate(self):
  stage(self.c,3,'Lidl',{'items':[{'description':'PLUMCAKE 1.79 x. 3'}]})
  with patch.dict(os.environ,{'TEST_MODE':'true'}):
   with self.assertRaises(PermissionError):approve_mapping(self.c,1,'Plum Cake',True)
  with patch.dict(os.environ,{'TEST_MODE':'false'}):
   with self.assertRaises(PermissionError):approve_mapping(self.c,1,'Plum Cake',False)
   approve_mapping(self.c,1,'Plum Cake',True)
  self.assertEqual(history(self.c),{'plum cake':{'Lidl':1}})
 def test_mapping_reuse(self):
  stage(self.c,3,'Lidl',{'items':[{'description':'PLUMCAKE 1.79 x. 3'}]})
  with patch.dict(os.environ,{'TEST_MODE':'false'}):
   approve_mapping(self.c,1,'Plum Cake',True)
   self.c.execute("INSERT INTO receipts VALUES(4,'other receipt','Lidl','needs_rescan',NULL)")
   stage(self.c,4,'Lidl',{'items':[{'description':'PLUMCAKE 1.79 x. 3'}]})
  self.assertEqual(history(self.c),{'plum cake':{'Lidl':2}})
  self.assertEqual(propose_catalog(self.c,{},2)[0]['store'],'Lidl')
 def test_duplicate(self):
  schema(self.c);fp=fingerprint('LIDL PLUMCAKE 1.79 x. 3',None)
  self.assertEqual(duplicate_for(self.c,fp,4),3)
  self.c.execute('INSERT INTO receipts VALUES(4,?, ?, ?, ?)',('LIDL PLUMCAKE 1.79 x. 3','Lidl','duplicate',3))
  stage(self.c,4,'Lidl',{'items':[{'description':'PLUMCAKE 1.79 x. 3'}]})
  self.assertEqual(len(pending(self.c)),0) # no mapping; duplicate suppressed
 def test_policy(self):self.assertEqual(policy(self.c)['catalog_update_mode'],'approval')
if __name__=='__main__':unittest.main()
