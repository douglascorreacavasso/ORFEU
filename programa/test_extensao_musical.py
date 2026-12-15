import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from extensao_musical import estender, parametros, registrar


class TestExtensao(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name);self.ff=imageio_ffmpeg.get_ffmpeg_exe();self.sr=24000
        t=np.arange(self.sr*6)/self.sr
        self.x=(.2*np.sin(2*np.pi*440*t)).astype(np.float32)
        self.src=self.p/"original.wav";sf.write(self.src,self.x,self.sr,subtype="FLOAT")
        self.calls=[]
    def fake(self, path,a,b,style,lyrics,side):
        x,sr=sf.read(path,dtype="float32",always_2d=True)
        self.calls.append((a,b,side))
        x[:]=.12
        dst=self.p/"candidate.wav";sf.write(dst,x,sr,subtype="FLOAT")
        return dst
    def test_ambos_lados(self):
        before=self.src.read_bytes()
        for lado in ("inicio","fim"):
            dst=self.p/(lado+".wav")
            r=estender(self.ff,self.src,dst,lado,5,"solo","",self.fake)
            y,sr=sf.read(dst,dtype="float32")
            i=r["original_inicio_amostra"]
            np.testing.assert_array_equal(y[i:i+len(self.x)],self.x)
            self.assertEqual((len(y),sr),(11*self.sr,self.sr))
            self.assertEqual(self.calls[-1],(0,5,"inicio") if lado=="inicio" else (6,11,"fim"))
            self.assertTrue(r["original_pcm_preservado"])
        self.assertEqual(self.src.read_bytes(),before)
    def test_silencio_e_duracao_invalida(self):
        dst=self.p/"final.wav"
        def bad(path,*args):
            x,sr=sf.read(path);sf.write(self.p/"bad.wav",np.zeros_like(x),sr);return self.p/"bad.wav"
        with self.assertRaises(RuntimeError):estender(self.ff,self.src,dst,"fim",5,"","",bad)
        def short(path,*args):
            sf.write(self.p/"short.wav",np.ones(self.sr),self.sr);return self.p/"short.wav"
        with self.assertRaises(RuntimeError):estender(self.ff,self.src,dst,"fim",5,"","",short)
        self.assertFalse(dst.exists())
    def test_validacao(self):
        for d in ({"lado":"meio"},{"segundos":1},{"segundos":"nan"},{"estilo":[]},None):
            with self.assertRaises(ValueError):parametros(d)
    def test_api(self):
        from flask import Flask
        app=Flask(__name__);saved=[]
        registrar(app,self.p,lambda:self.ff,self.fake,lambda *a,**k:saved.append(a))
        c=app.test_client()
        r=c.post("/api/musica/estender",json={"url":"/gerados/original.wav","segundos":5})
        self.assertEqual(r.status_code,200,r.json);self.assertEqual(len(saved),1)
        r=c.post("/api/musica/estender",json={"url":"/gerados/../original.wav"})
        self.assertEqual(r.status_code,422);self.assertEqual(len(saved),1)
if __name__=="__main__":unittest.main()
