import tempfile
import unittest
from pathlib import Path
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from mix_profissional import controles, mixar


class TestMix(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.ff = imageio_ffmpeg.get_ffmpeg_exe()
        self.sr = 48000
        self.src = self.p / "a.wav"
        t = np.arange(self.sr) / self.sr
        sf.write(self.src, np.column_stack((.2*np.sin(2*np.pi*440*t), .1*np.sin(2*np.pi*880*t))), self.sr, subtype="PCM_24")

    def test_controles(self):
        self.assertEqual(controles({}), ("mp3", None, ""))
        self.assertEqual(controles({"formato":"flac", "seed":"0", "compasso":"6"}), ("flac", 0, "6"))
        for d in ({"seed":-1}, {"seed":True}, {"seed":"1.2"}, {"seed":"999999999999"}, {"compasso":"7"}, {"formato":"exe"}):
            with self.assertRaises(ValueError): controles(d)

    def test_lossless(self):
        original = self.src.read_bytes()
        for fmt, ext, subtype in (("wav", ".wav", "PCM_24"), ("flac", ".flac", "PCM_24"), ("wav32", ".wav", "FLOAT")):
            dst = self.p / (fmt+ext)
            mixar(self.ff, [(self.src,0,0)], dst, fmt)
            y, sr = sf.read(dst); x, _ = sf.read(self.src)
            self.assertEqual(sr,self.sr)
            self.assertEqual(y.shape,x.shape)
            self.assertEqual(sf.info(dst).subtype,subtype)
            self.assertLess(np.max(np.abs(y-x)),2e-6)
        self.assertEqual(self.src.read_bytes(),original)

    def test_balanco_e_ganho(self):
        dst=self.p/"left.wav"
        mixar(self.ff,[(self.src,-6,-1)],dst)
        x,_=sf.read(self.src);y,_=sf.read(dst)
        self.assertLess(np.max(np.abs(y[:,1])),1e-6)
        self.assertLess(np.max(np.abs(y[:,0]-x[:,0]*10**(-6/20))),2e-6)

    def test_limite_e_duracao(self):
        dst=self.p/"mix.wav"
        mixar(self.ff,[(self.src,12,0)]*4,dst)
        y,sr=sf.read(dst)
        self.assertEqual(len(y),sr)
        self.assertLessEqual(np.max(np.abs(y)),.892)

    def test_falha_atomica(self):
        dst=self.p/"keep.wav"; dst.write_bytes(b"keep")
        bad=self.p/"bad.wav";bad.write_bytes(b"invalid")
        with self.assertRaises(RuntimeError): mixar(self.ff,[(bad,0,0)],dst)
        self.assertEqual(dst.read_bytes(),b"keep")
        self.assertFalse(list(self.p.glob(".mix-*")))
        with self.assertRaises(ValueError): mixar(self.ff,[(self.src,0,0)],self.src)

if __name__ == "__main__": unittest.main()
