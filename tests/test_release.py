import unittest,sqlite3
from optimizer import optimize_shopping_list as opt
from history import history_from_db
from habit_learning import reliable_candidates
class ReleaseTests(unittest.TestCase):
 def test_equal_consolidate(self):
  r=opt(['Cheese'],{'cheese':{'Pavi/Pama':10,'Eurospin':7}},{'Cheese':['Pavi/Pama','Eurospin']},{'Eurospin':['Pasta']})
  self.assertEqual(r['assignments']['Cheese']['store'],'Eurospin')
 def test_strong_history(self):
  r=opt(['Cheese'],{'cheese':{'Pavi/Pama':10,'Eurospin':6}},{'Cheese':['Pavi/Pama','Eurospin']},{'Eurospin':['Pasta']})
  self.assertEqual(r['assignments']['Cheese']['store'],'Pavi/Pama')
 def test_catalog_constraint(self):
  r=opt(['Cheese'],{'cheese':{'Pavi/Pama':10,'Eurospin':9}},{'Cheese':['Eurospin']})
  self.assertEqual(r['assignments']['Cheese']['store'],'Eurospin')
 def test_no_history_priority(self):
  r=opt(['Milk'],{}, {'Milk':['Lidl','Eurospin']})
  self.assertEqual(r['assignments']['Milk']['store'],'Eurospin')
 def test_unknown_lidl_flagged(self):
  r=opt(['Mystery'],{}, {})
  self.assertEqual(r['assignments']['Mystery']['reason'],'unmatched_catalog_fallback_unconfirmed')
 def test_preference_blocked_if_unconfirmed(self):
  r=opt(['Milk'],{}, {'Milk':['Lidl']},preferences={'Milk':'Pavi/Pama'})
  self.assertIsNone(r['assignments']['Milk']['store'])
 def test_history_dedup(self):
  c=sqlite3.connect(':memory:');c.executescript('CREATE TABLE receipts(id INTEGER,store TEXT,status TEXT,duplicate_of INTEGER);CREATE TABLE items(receipt_id INTEGER,match TEXT,kind TEXT,price_source TEXT);INSERT INTO receipts VALUES(1,"Lidl","partial",NULL),(2,"Lidl","duplicate",1);INSERT INTO items VALUES(1,"Milk","product","observed"),(1,"Milk","product","observed"),(2,"Milk","product","observed");')
  self.assertEqual(history_from_db(c),{'milk':{'Lidl':1}})
 def test_habit_filter(self):
  p={'items':[{'description':'Milk','price_source':'observed'},{'description':'Unknown','price_source':'observed'},{'description':'Cheese','price_source':'column_paired'}]}
  self.assertEqual(reliable_candidates(p,{'milk':'Milk','cheese':'Cheese'}),['Milk'])
if __name__=='__main__':unittest.main()
