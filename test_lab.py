import unittest,datetime,json,copy
from lab import new,advance,passes
class TestPaper(unittest.TestCase):
 def setUp(self):
  self.days=[(datetime.date(2025,1,1)+datetime.timedelta(days=i)).isoformat() for i in range(245)]
  self.q={s:{d:(1 if s=='GBPUSD=X' else 100+i) for i,d in enumerate(self.days)} for s in ('VT','GBPUSD=X','A')}
  self.f={'A':[['2025-01-05','2024-12-31',200,100,0]]}
  self.x=new()
 def go(self,n):advance(self.x,self.q,self.f,self.days[n],1,1)
 def test_orders(self):
  self.go(230)
  a,b,c=self.x['accounts']
  self.assertEqual(len(self.x['trades']),1)
  self.assertAlmostEqual(c['cash'],0)
  self.assertEqual(a['cash'],100)
  self.go(231)
  self.assertEqual(len(self.x['trades']),3)
  backup=copy.deepcopy(self.x);self.go(231)
  self.assertEqual(self.x,backup)
  self.q['A'][self.days[231]]=150
  self.go(232);self.assertEqual(a['orders'][0][1],'Sell')
  self.go(233);self.assertFalse(a['pos'])
 def test_missing(self):
  self.go(230)
  del self.q['A'][self.days[230]]
  with self.assertRaises(ValueError):self.go(231)
 def test_filing(self):
  self.assertIsNone(passes(self.f['A'],'2025-01-05'))
  self.assertTrue(passes(self.f['A'],'2025-01-06'))
  self.assertFalse(passes([['2025-01-05','2024-12-31',200,100,620]],'2025-01-06'))
 def test_catchup(self):
  self.go(230);self.go(234)
  self.assertEqual(len(self.x['days']),5)
  self.assertEqual(len(self.x['trades']),3)
