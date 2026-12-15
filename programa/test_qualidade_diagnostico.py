import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from qualidade_diagnostico import curva, salvar_historico, historico


class TestDiagnostico(unittest.TestCase):
    def test_curva_real(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.wav'; sr=48000
            t=np.arange(sr*5)/sr
            x=np.concatenate([np.zeros(sr*2), .05*np.sin(2*np.pi*440*t), .5*np.sin(2*np.pi*440*t)])
            sf.write(p,x,sr)
            r=curva(imageio_ffmpeg.get_ffmpeg_exe(),p)
            self.assertAlmostEqual(r['duracao_medida'],12,delta=.11)
            self.assertTrue(all(m is None for t,m,s in r['pontos'] if t<1.9))
            baixo=[m for t,m,s in r['pontos'] if 3<t<6 and m is not None]
            alto=[m for t,m,s in r['pontos'] if 8<t<11 and m is not None]
            self.assertAlmostEqual(np.mean(alto)-np.mean(baixo),20,delta=.3)
            self.assertTrue(all(s is None for t,m,s in r['pontos'] if t<2.99))
            self.assertLessEqual(len(r['pontos']),600)
    def test_historico_persistente_e_origem_alterada(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/'a.wav';b=p/'qualidade_b.wav';c=p/'qualidade_c.wav'
            a.write_bytes(b'a');b.write_bytes(b'b');c.write_bytes(b'c')
            resolver=lambda u:p/Path(u).name
            for x in (b,c):
                salvar_historico(p/'hist','/gerados/a.wav',a,'/gerados/'+x.name,x,{'antes':{'lufs':-20}})
            self.assertEqual(len(historico(p/'hist',resolver)),2)
            b.unlink();self.assertEqual(len(historico(p/'hist',resolver)),1)
            a.write_bytes(b'alterado');self.assertEqual(historico(p/'hist',resolver),[])
    def test_audio_invalido(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.wav';p.write_bytes(b'bad')
            with self.assertRaises(RuntimeError):curva(imageio_ffmpeg.get_ffmpeg_exe(),p)

if __name__=='__main__':unittest.main()
