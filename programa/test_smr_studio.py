import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from smr_studio import renderizar,validar,registrar
from arranjo import fonte

class TestSMR(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name);self.ff=imageio_ffmpeg.get_ffmpeg_exe()
        self.p={"duracao":4,"fade":.1,"ruido":"nenhum","portadora":220,"diferenca":13.5}
    def render(self,**kw):return renderizar(self.ff,self.out,{**self.p,**kw})
    def peaks(self,y):
        z=y[48000:144000];f=np.fft.rfftfreq(len(z),1/48000)
        return [f[np.argmax(np.abs(np.fft.rfft(z[:,i])))] for i in range(2)]
    def test_binaural(self):
        x,m=self.render()
        self.assertEqual(x.shape,(192000,2));self.assertEqual(self.peaks(x),[220,233.5])
        self.assertTrue(np.all(x[0]==0) and np.all(x[-1]==0))
        self.assertLessEqual(m["pico_dbfs"],-6)
    def test_monaural_isocronico(self):
        for mode in ("monaural","isocronico"):
            x,_=self.render(modo=mode)
            np.testing.assert_array_equal(x[:,0],x[:,1])
            z=x[48000:144000,0];spec=np.abs(np.fft.rfft(z));f=np.fft.rfftfreq(len(z),1/48000)
            self.assertGreater(spec[np.argmin(abs(f-233.5))],100)
    def test_noise_seed(self):
        for noise in ("branco","rosa","marrom"):
            x,m=self.render(modo="texturas",ruido=noise)
            y,_=self.render(modo="texturas",ruido=noise)
            np.testing.assert_array_equal(x,y);self.assertGreater(float(np.std(x)),0)
            self.assertTrue(np.isfinite(x).all())
    def test_sample_preservado(self):
        path=self.out/"water.wav";sf.write(path,np.full(48000,.2),48000,subtype="FLOAT")
        old=path.read_bytes();s=fonte(self.out,"/gerados/water.wav")
        sample={"url":s["url"],"identidade":s["identidade"],"inicio_ms":0,"duracao_ms":1000,"ganho_db":0,"balanco":-1}
        x,_=self.render(modo="texturas",samples=[sample,None])
        self.assertTrue(np.all(x[:,1]==0));self.assertAlmostEqual(float(x[30000,0]),.2,places=5)
        self.assertEqual(path.read_bytes(),old)
        sf.write(path,np.zeros(24000),48000)
        with self.assertRaises(ValueError):self.render(modo="texturas",samples=[sample,None])
    def test_limites_e_api(self):
        from flask import Flask
        for bad in ({"diferenca":0},{"teto_db":0},{"fade":3},{"modo":"errado"},{"seed":True},{"samples":[]},{"modo":"texturas"}):
            with self.assertRaises(ValueError):validar(self.out,{**self.p,**bad})
        app=Flask(__name__);data=self.out/"data";saved=[]
        registrar(app,self.out,data,lambda:self.ff,lambda *a,**kw:saved.append(a))
        c=app.test_client();self.assertFalse(c.get("/api/smr/projeto").json["salvo"])
        self.assertEqual(c.post("/api/smr/projeto",json=self.p).status_code,200)
        self.assertTrue(c.get("/api/smr/projeto").json["salvo"]);self.assertTrue((data/"smr_projeto.json").is_file())
        r=c.post("/api/smr/render",json={"projeto":self.p,"biblioteca":True})
        self.assertEqual(r.status_code,200,r.json);self.assertEqual(len(saved),1)
        self.assertEqual(sf.info(self.out/Path(r.json["url"]).name).frames,192000)
if __name__=="__main__":unittest.main()
