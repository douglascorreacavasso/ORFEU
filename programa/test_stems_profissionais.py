import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from stems_profissionais import pacote, registrar


class TestStems(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.ff = imageio_ffmpeg.get_ffmpeg_exe()
        self.a, self.b = self.p/"a.wav", self.p/"b.wav"
        sf.write(self.a, np.array([.1, .2, -.1]+[0.]*4797), 48000, subtype="FLOAT")
        sf.write(self.b, np.column_stack((np.ones(9600)*.25, np.ones(9600)*-.25)), 48000, subtype="FLOAT")
        self.tracks = [{"path":self.a,"nome":"voz","mudo":True,"ganho_db":-6},
                       {"path":self.b,"nome":"voz","pan":1,"solo":True}]

    def test_alinhamento_e_seco(self):
        for fmt, subtype in (("wav32","FLOAT"),("wav","PCM_24"),("flac","PCM_24")):
            dest = self.p/(fmt+".zip")
            before = self.a.read_bytes()
            m = pacote(self.ff,self.tracks,dest,fmt)
            self.assertEqual(m["frames"],9600)
            self.assertEqual(m["pistas"][0]["silencio_final_amostras"],4800)
            with zipfile.ZipFile(dest) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(json.loads(z.read("ORFEU_projeto.json")),m)
                self.assertEqual(len(z.namelist()),4)
                for i,p in enumerate(m["pistas"]):
                    data=z.read(p["arquivo"])
                    self.assertEqual(hashlib.sha256(data).hexdigest(),p["sha256"])
                    f=self.p/p["arquivo"];f.write_bytes(data)
                    y,sr=sf.read(f)
                    self.assertEqual((len(y),sr,sf.info(f).subtype),(9600,48000,subtype))
                    if i==0:
                        self.assertAlmostEqual(y[1,0],.2,delta=2e-6)
                        self.assertTrue(np.all(y[4800:]==0))
                    else:
                        self.assertAlmostEqual(y[0,0],.25,delta=2e-6)
                        self.assertAlmostEqual(y[0,1],-.25,delta=2e-6)
            self.assertEqual(before,self.a.read_bytes())

    def test_resample(self):
        m=pacote(self.ff,self.tracks,self.p/"r.zip",taxa=44100)
        self.assertEqual(m["frames"],8820)

    def test_rejeita_clipping_e_falha_atomica(self):
        dest=self.p/"existing.zip";dest.write_bytes(b"keep")
        sf.write(self.a,np.ones(4800)*1.2,48000,subtype="FLOAT")
        with self.assertRaises(ValueError): pacote(self.ff,self.tracks,dest,"wav")
        self.assertEqual(dest.read_bytes(),b"keep")
        pacote(self.ff,self.tracks,dest,"wav32")
        self.assertTrue(zipfile.is_zipfile(dest))
        self.assertFalse(list(self.p.glob(".stems-*")))

    def test_api(self):
        from flask import Flask
        app=Flask(__name__)
        registrar(app,self.p,lambda:self.ff)
        c=app.test_client()
        r=c.post("/api/estudio/pacote",json={"faixas":[{"url":"/gerados/a.wav"}]})
        self.assertEqual(r.status_code,200,r.json)
        dl=c.get(r.json["url"])
        self.assertEqual(dl.status_code,200)
        self.assertIn("attachment",dl.headers["Content-Disposition"])
        dl.close()
        r=c.post("/api/estudio/pacote",json={"faixas":[{"url":"/gerados/../a.wav"}]})
        self.assertEqual(r.status_code,422)
        self.assertEqual(c.get("/api/estudio/pacote/a.wav").status_code,404)

if __name__=="__main__":unittest.main()
