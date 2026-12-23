import json,math,pathlib,tempfile,unittest
from redesign_calibration import fit,validate,classify,VERSION,SCHEMA
def row(i,version=VERSION,coverage='full_track'):
 return {'estimator_version':version,'bpm_est':100+i%35,'rhythm_conf':.3+i%6/10,'centroid_hz':420+i%50,'rms_range_db':5+i%4,'window_energy_span_db':2+i%7,'stereo_side_fraction':.1,'clip_fraction':0.,'identity':'not_exported','native_quality':{'coverage':coverage,'lufs':-13+i%7,'true_peak':-.5+i%3/10,'lra':4+i%4}}
class Calibration(unittest.TestCase):
 def profile(self):
  return fit([(i,row(i,coverage='60_second_window' if i%6==0 else 'full_track')) for i in range(300)]+[(i+500,row(i,version='legacy',coverage=None)) for i in range(35)])
 def test_disjoint_retrospective_split(self):
  p=self.profile();self.assertEqual(p,self.profile());self.assertEqual(p['fit_n']+p['holdout_n'],300);self.assertEqual(p['versions']['legacy']['lufs']['n'],0)
  self.assertEqual(p['coverage_types'][VERSION]['60_second_window'],50);self.assertFalse(p['trained_model']);self.assertFalse(p['auto_apply'])
 def test_minimum(self):
  with self.assertRaises(ValueError):fit([(1,row(1))])
 def test_schema_and_privacy(self):
  p=self.profile();p['private_path']='should not leave backend';q=validate(p);self.assertNotIn('private_path',q);self.assertNotIn('identity',json.dumps(q))
  p['bands']['lufs']['p95']=float('nan')
  with self.assertRaises(ValueError):validate(p)
 def test_classification_only(self):
  q=validate(self.profile());r=classify(q,{'lufs':-12,'true_peak':-.5,'lra':6});self.assertFalse(r['auto_apply']);self.assertTrue(r['not_quality_rating']);self.assertEqual(len(r['reference_position']),3)
  self.assertFalse(classify(None,{})['available'])
if __name__=='__main__':unittest.main()
