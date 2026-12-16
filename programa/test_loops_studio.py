import io
import tempfile
import unittest
from pathlib import Path
import imageio_ffmpeg
import mido
import numpy as np
import soundfile as sf
from arranjo import fonte
from loops_studio import renderizar, validar, midi_bytes, frame

class TestLoops(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name);self.ff=imageio_ffmpeg.get_ffmpeg_exe()
        self.p={"bpm":120,"compassos":1,"seed":42,"pads":[{"passos":[0]*16} for _ in range(6)]}
        self.p["pads"][0]["passos"][0]=100
        self.p["pads"][1]["passos"][4]=110

    def test_determinismo_e_duracao(self):
        self.p.update(bpm=137.5,compassos=3,swing=.25)
        x,m=renderizar(self.ff,self.out,self.p);y,_=renderizar(self.ff,self.out,self.p)
        self.assertEqual(x.shape,(round(3*240/137.5*48000),2))
        self.assertEqual(m["hits"],6)
        np.testing.assert_array_equal(x,y)
        self.assertLessEqual(float(np.max(np.abs(x))),.950001)
        self.assertTrue(np.isfinite(x).all())
        self.assertGreater(frame(self.p,1),round(48000*60/137.5/4))

    def test_sample_recorte_cauda_e_mute(self):
        path=self.out/"sample.wav"
        sf.write(path,np.r_[np.zeros(4800),np.full(9600,.25),np.zeros(4800)],48000,subtype="FLOAT")
        info=fonte(self.out,"/gerados/sample.wav")
        original=path.read_bytes()
        self.p["pads"][0].update(passos=[0]*15+[127],sample={"url":info["url"],"identidade":info["identidade"],"inicio_ms":100,"duracao_ms":200},balanco=-1)
        self.p["pads"][1]["mudo"]=True
        x,m=renderizar(self.ff,self.out,self.p)
        self.assertEqual(m["hits"],1)
        self.assertTrue(np.all(x[:,1]==0))
        self.assertAlmostEqual(float(x[1000,0]),.25,places=5)
        self.assertAlmostEqual(float(x[91000,0]),.25,places=5)
        self.assertEqual(path.read_bytes(),original)
        sf.write(path,np.zeros(4800),48000)
        with self.assertRaises(ValueError):renderizar(self.ff,self.out,self.p)

    def test_midi(self):
        self.p.update(compassos=2,swing=.25)
        self.p["pads"][2]["passos"][1]=80
        f=mido.MidiFile(file=io.BytesIO(midi_bytes(self.out,self.p)))
        tick=0;hits=[]
        for e in f.tracks[0]:
            tick+=e.time
            if e.type=="note_on":hits.append((tick,e.channel,e.note,e.velocity))
        self.assertEqual(tick,3840)
        self.assertIn((150,9,42,80),hits)
        self.assertEqual(len(hits),6)

    def test_invalidos(self):
        for key,value in (("bpm",0),("swing",.8),("compassos",9),("seed",True)):
            p={**self.p,key:value}
            with self.assertRaises(ValueError):validar(self.out,p)
        self.p["pads"][0]["passos"]=[128]*16
        with self.assertRaises(ValueError):validar(self.out,self.p)

    def test_api(self):
        from flask import Flask
        from loops_studio import registrar
        app=Flask(__name__);saved=[]
        registrar(app,self.out,lambda:self.ff,lambda *a,**k:saved.append(a))
        c=app.test_client()
        self.assertEqual(len(c.get("/api/loops/catalogo").json["pads"]),6)
        r=c.post("/api/loops/render",json={"projeto":self.p,"biblioteca":True})
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(len(saved),1)
        self.assertEqual(sf.info(self.out/Path(r.json["url"]).name).frames,96000)
        self.assertTrue(c.post("/api/loops/midi",json=self.p).data.startswith(b"MThd"))

if __name__=="__main__":unittest.main()
