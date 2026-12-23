"""Synthetic-only held-out regression for native ORFEU voice signal measurements."""
import ast,pathlib,unittest
import numpy as np
def load_native(src):
 tree=ast.parse(src.read_text(encoding='utf8'));ns={}
 exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='medir_voz'],type_ignores=[]),str(src),'exec'),ns)
 return ns['medir_voz']
class VoiceSignal(unittest.TestCase):
 def test_fresh_periodic_and_noise(self):
  fn=load_native(pathlib.Path(__file__).with_name('aprender_musicas.py'));sr=16000;t=np.arange(5*sr)/sr;rng=np.random.default_rng(906781)
  for hz,rate,depth in [(122,4.8,.5),(148,5.7,.42),(193,6.2,.52),(225,7.4,.52),(278,5.4,.55),(402,6.6,.42),(132,0,0),(212,0,0),(360,0,0)]:
   f=hz*2**(depth*np.sin(2*np.pi*rate*t)/12);phase=2*np.pi*np.cumsum(f)/sr
   signal=.06*sum(np.sin(h*phase+rng.uniform(0,.25))/h for h in range(1,7))
   signal*=np.minimum(1,t/.09)*np.minimum(1,(5-t)/.12);signal+=rng.normal(0,.0025,len(t))
   q=fn(signal,sr);self.assertIsNotNone(q);self.assertLess(abs(q['voz_hz']-hz)/hz,.03)
   if rate:self.assertLess(abs(q['vibrato_hz']-rate),.3)
   else:self.assertEqual(q['vibrato'],'sem');self.assertEqual(q['vibrato_hz'],0)
  for i in range(4):
   noise=rng.normal(0,.03,len(t))*(.5+.5*np.sin(2*np.pi*(2+i)*t)**2)
   self.assertIsNone(fn(noise,sr))
  self.assertIsNone(fn(np.zeros_like(t),sr))
if __name__=='__main__':unittest.main()
