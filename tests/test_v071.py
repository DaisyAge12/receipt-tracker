import unittest,sqlite3
from product_identity import clean_description,resolve_product
from habit_history import stage_receipt,approve_observation,history_from_approved,pending_observations
class V071Tests(unittest.TestCase):
 def test_plumcake(self):self.assertEqual(clean_description('PLUMCAKE 1.79 x. 3'),'PLUMCAKE')
 def test_quantity_first(self):self.assertEqual(clean_description('PLUMCAKE x 3 1.79'),'PLUMCAKE')
 def test_product_name_without_price(self):self.assertEqual(clean_description('MILK FULL FAT'),'MILK FULL FAT')
 def test_exact_whitespace_equivalence(self):self.assertEqual(resolve_product('PLUMCAKE 1.79 x. 3',{'plum cake':{'name':'Plum Cake'}}),('PLUMCAKE','Plum Cake'))
 def test_unknown_not_guessed(self):self.assertEqual(resolve_product('MYSTERY 1.79',{}),('MYSTERY',None))
 def test_approval_required_and_no_total(self):
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.execute('CREATE TABLE receipts(id INTEGER,store TEXT,status TEXT,duplicate_of INTEGER)')
  c.execute("INSERT INTO receipts VALUES(3,'Lidl','needs_rescan',NULL)")
  parsed={'items':[{'description':'PLUMCAKE 1.79 x. 3','quantity':3}]}
  catalog={'plum cake':{'name':'Plum Cake'}}
  stage_receipt(c,3,'Lidl',parsed,catalog)
  self.assertEqual(history_from_approved(c),{})
  self.assertEqual(len(pending_observations(c)),1)
  self.assertTrue(approve_observation(c,3,'Plum Cake'))
  self.assertEqual(history_from_approved(c),{'plum cake':{'Lidl':1}})
  stage_receipt(c,3,'Lidl',parsed,catalog)
  self.assertEqual(history_from_approved(c),{'plum cake':{'Lidl':1}})
 def test_duplicate_excluded(self):
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.execute('CREATE TABLE receipts(id INTEGER,store TEXT,status TEXT,duplicate_of INTEGER)')
  c.execute("INSERT INTO receipts VALUES(3,'Lidl','duplicate',1)")
  stage_receipt(c,3,'Lidl',{'items':[{'description':'Plum Cake'}]},{'plum cake':{'name':'Plum Cake'}})
  approve_observation(c,3,'Plum Cake')
  self.assertEqual(history_from_approved(c),{})
if __name__=='__main__':unittest.main()
