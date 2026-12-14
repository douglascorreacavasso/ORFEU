import math
import tempfile
import wave
import struct
import unittest
from pathlib import Path
import imageio_ffmpeg
from editor_musical import intervalo, ganho, duracao, colar_regiao, efeito_regiao, substituir_pista, _pcm, montar_deltas, sintetizar_notas, camada_guia, destino_referencia, cadeia_efeitos

def tone(path, freq=220, seconds=3):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h",int(7000*math.sin(2*math.pi*freq*i/16000))) for i in range(16000*seconds)))

class EditorTest(unittest.TestCase):
    def test_intervalo(self):
        self.assertEqual(intervalo({"inicio":1,"fim":2},3),(1,2))
        for a,b in [(2,1),(-1,2),(0,5),(float("nan"),2)]:
            with self.assertRaises(ValueError):intervalo({"inicio":a,"fim":b},3)
    def test_ganho_real_preserva_original(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"a.wav";dst=Path(d)/"b.wav";tone(src);original=src.read_bytes()
            ff=imageio_ffmpeg.get_ffmpeg_exe();self.assertAlmostEqual(duracao(ff,src),3,places=2)
            ganho(ff,src,dst,1,2,-12)
            self.assertEqual(src.read_bytes(),original)
            with wave.open(str(dst)) as w:s=struct.unpack("<"+"h"*w.getnframes(),w.readframes(w.getnframes()))
            def rms(a,b):return math.sqrt(sum(x*x for x in s[a:b])/(b-a))
            self.assertLess(rms(18000,28000),rms(1000,10000)*.35)
            self.assertAlmostEqual(rms(35000,45000)/rms(1000,10000),1,places=2)
    def test_colagem_preserva_fora_da_regiao(self):
        import numpy as np
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"a.wav";candidate=Path(d)/"b.wav";dst=Path(d)/"c.wav"
            tone(src,220);tone(candidate,660)
            ff=imageio_ffmpeg.get_ffmpeg_exe()
            colar_regiao(ff,src,candidate,dst,1,2,sr=16000)
            def pcm(p):
                return np.frombuffer(subprocess.check_output([ff,"-v","error","-i",str(p),"-ar","16000","-ac","2","-f","f32le","pipe:1"]),dtype="<f4").reshape(-1,2)
            a,b,c=pcm(src),pcm(candidate),pcm(dst)
            self.assertTrue(np.array_equal(a[:16000],c[:16000]))
            self.assertTrue(np.array_equal(a[32000:],c[32000:]))
            self.assertTrue(np.array_equal(b[16500:31500],c[16500:31500]))
            self.assertEqual(len(a),len(c))
    def test_efeitos_e_pista_preservam_fora_da_selecao(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"mix.wav";stem=Path(d)/"stem.wav";dst=Path(d)/"out.wav"
            tone(src,220);tone(stem,440)
            ff=imageio_ffmpeg.get_ffmpeg_exe();a=_pcm(ff,src,16000);s=_pcm(ff,stem,16000)
            for op,value in [("mute",0),("gain",-6),("fade_in",0),("fade_out",0),("reverse",0),("lowpass",1200),("highpass",200),("eq_low",3),("eq_high",-3),("compress",-22),("denoise",12),("deesser",0),("normalize",-3),("pan",.5)]:
                with self.subTest(op=op):
                    efeito_regiao(ff,src,dst,1,2,op,value,stem,sr=16000)
                    b=_pcm(ff,dst,16000)
                    self.assertEqual(len(b),len(a));self.assertTrue(np.array_equal(a[:16000],b[:16000]));self.assertTrue(np.array_equal(a[32000:],b[32000:]))
                    self.assertTrue(np.isfinite(b).all())
            efeito_regiao(ff,src,dst,1,2,"mute",0,stem,sr=16000)
            b=_pcm(ff,dst,16000)
            np.testing.assert_allclose(b[16500:31500],a[16500:31500]-s[16500:31500],atol=1e-7)
            efeito_regiao(ff,src,dst,1,2,"export",0,stem,sr=16000)
            self.assertEqual(len(_pcm(ff,dst,16000)),16000)
            with self.assertRaises(ValueError):efeito_regiao(ff,src,dst,1,2,"gain",999,stem,sr=16000)
    def test_substituir_pista_por_delta(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"mix.wav";stem=Path(d)/"stem.wav";new=Path(d)/"new.wav";dst=Path(d)/"out.wav"
            tone(src,220);tone(stem,440);tone(new,660)
            ff=imageio_ffmpeg.get_ffmpeg_exe();substituir_pista(ff,src,stem,new,dst,1,2,sr=16000)
            a,s,n,b=[_pcm(ff,x,16000) for x in (src,stem,new,dst)]
            self.assertTrue(np.array_equal(a[:16000],b[:16000]));self.assertTrue(np.array_equal(a[32000:],b[32000:]))
            np.testing.assert_allclose(b[16500:31500],a[16500:31500]+n[16500:31500]-s[16500:31500],atol=1e-7)
    def test_montagem_multiplas_pistas(self):
        import numpy as np
        x=np.zeros((100,2),dtype=np.float32)
        a={"lo":5,"hi":20,"alvo":"vocals","delta":np.ones((15,2),np.float32)*.1}
        b={"lo":15,"hi":25,"alvo":"drums","delta":np.ones((10,2),np.float32)*.2}
        c={"lo":50,"hi":52,"alvo":"piano","delta":np.ones((2,2),np.float32)*.3}
        y=montar_deltas(x,[a,b,c])
        np.testing.assert_allclose(y[15:20],.3);np.testing.assert_array_equal(y[25:50],x[25:50])
        np.testing.assert_array_equal(y[52:],x[52:])
        with self.assertRaises(ValueError):montar_deltas(x,[a,{**b,"alvo":"vocals"}])
        with self.assertRaises(ValueError):montar_deltas(x,[a,{**b,"alvo":"mix"}])
    def test_guia_notas_destino(self):
        import numpy as np
        sr=8000
        guide=sintetizar_notas([(0,.5,69,127,0),(.5,1,72,127,0)],1,sr)
        x=np.zeros((4*sr,2),dtype=np.float32)
        self.assertEqual(destino_referencia({"destino":"final"},4,1),(3,4))
        y=camada_guia(x,guide,1,3,sr)
        self.assertTrue(np.array_equal(x[:sr],y[:sr]))
        self.assertTrue(np.array_equal(x[3*sr:],y[3*sr:]))
        self.assertTrue(np.array_equal(y[sr+200:2*sr-200],y[2*sr+200:3*sr-200]))
        spectrum=np.abs(np.fft.rfft(guide[400:3600,0]));freq=np.argmax(spectrum)*sr/3200
        self.assertAlmostEqual(freq,440,delta=3)
    def test_cadeia_multiplos_efeitos(self):
        import numpy as np
        x=np.ones((8000,2),np.float32)*.1
        ff=imageio_ffmpeg.get_ffmpeg_exe()
        y=cadeia_efeitos(ff,x,[{"op":"gain","valor":-6},{"op":"gain","valor":-6}],8000)
        np.testing.assert_allclose(y,x*10**(-12/20),atol=1e-6)
    def test_extracao_real_melodia_monofonica(self):
        import numpy as np
        from midi_orfeu import notas_melodia
        sr=22050
        y=np.concatenate([.2*np.sin(2*np.pi*f*np.arange(sr)/sr) for f in (440,523.251)])
        notes=notas_melodia(y,sr)
        self.assertTrue(any(n[2]==69 for n in notes),notes)
        self.assertTrue(any(n[2]==72 for n in notes),notes)
if __name__=="__main__":unittest.main()
