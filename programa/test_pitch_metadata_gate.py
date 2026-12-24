import unittest, warnings
import numpy as np
from medir_vozes_e_faixas import pitch_compare,pitch_timeline

class Gate(unittest.TestCase):
    def test_invalid_frame_rejected(self):
        x=np.array([0.]*20)
        y=np.full(20,440.)
        with warnings.catch_warnings():
            warnings.simplefilter('error',RuntimeWarning)
            r=pitch_compare(x,y)
        self.assertEqual(r['quadros_comparaveis'],0)
        self.assertIsNone(r['erro_mediano_cents'])
        self.assertEqual(r['cobertura_vozeada'],0.)
    def test_same_valid(self):
        x=np.full(25,440.)
        r=pitch_compare(x,x)
        self.assertEqual(r['quadros_comparaveis'],25)
        self.assertEqual(r['erro_mediano_cents'],0.)
        self.assertEqual(r['cobertura_vozeada'],1.)
    def test_invalid_outside_estimator_domain(self):
        x=np.array([1e300,1e-300,0.,-440.,np.inf,np.nan]*5)
        y=np.full(len(x),440.)
        with warnings.catch_warnings():
            warnings.simplefilter('error',RuntimeWarning)
            r=pitch_compare(x,y)
            timeline=pitch_timeline(x,y)
        self.assertEqual(r['quadros_comparaveis'],0)
        self.assertTrue(all(z['original'] is None and z['erro_cents'] is None for z in timeline))
    def test_missing_and_unmatched_tail_not_bridged(self):
        x=np.r_[np.full(25,440.),np.full(25,np.nan),np.full(25,440.)]
        y=np.r_[np.full(25,440.),np.full(25,440.)]
        r=pitch_compare(x,y)
        self.assertEqual(r['quadros_comparaveis'],25)
        self.assertEqual(r['cobertura_vozeada'],.5)
        t=pitch_timeline(x,y)
        self.assertIsNone(t[1]['original']);self.assertIsNone(t[1]['erro_cents'])
        self.assertIsNone(t[2]['candidata']);self.assertIsNone(t[2]['erro_cents'])
    def test_reject_invalid_window(self):
        x=np.full(25,440.)
        for v in [0,-1,float('nan'),float('inf')]:
            with self.subTest(v=v),self.assertRaises(ValueError):pitch_timeline(x,x,v)
    def test_reject_matrix(self):
        with self.assertRaises(ValueError):pitch_compare(np.ones((3,3))*440,np.ones(3)*440)
    def test_short_valid_abstains(self):
        x=np.full(9,440.)
        self.assertIsNone(pitch_compare(x,x)['erro_mediano_cents'])
    def test_finite_bounded_result(self):
        a=np.full(25,65.)
        b=np.full(25,1000.)
        r=pitch_compare(a,b)
        self.assertTrue(np.isfinite(r['erro_mediano_cents']))
        self.assertEqual(r['proporcao_ate_50_cents'],0.)
if __name__=='__main__':unittest.main(verbosity=2)
