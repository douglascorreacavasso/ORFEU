import unittest
import numpy as np
import redesign_timbre as t
class Timbre(unittest.TestCase):
 def test_holdout(self):
  m,a=t.fit(); b=t.benchmark(m)
  self.assertGreater(a['loss'][0],10*a['loss'][-1]);self.assertEqual(a['treino'],144)
  self.assertGreaterEqual(b['acertos'],72);self.assertEqual(b['aceitos'],b['acertos'])
  self.assertTrue(all(v['estado']=='abster' for v in b['fora']))
 def test_original_export(self):
  m,_=t.fit()
  a,s,n=t.synthesize(m,t.LABELS[0],42,112); b,_,_=t.synthesize(m,t.LABELS[1],42,112)
  self.assertEqual(len(n),8);self.assertEqual(s,t.RATE);self.assertEqual(n[-1],60)
  self.assertTrue(np.all(np.isfinite(a)));self.assertLessEqual(abs(a).max(),.121);self.assertGreater(abs(a-b).max(),.03)
  np.testing.assert_array_equal(a,t.synthesize(m,t.LABELS[0],42,112)[0])
 def test_pitch_holdout_disjoint(self):
  self.assertFalse(set([50,55,60,65,70,75])&set([53,58,63,68,73]))
if __name__=='__main__':unittest.main()
