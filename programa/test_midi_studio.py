import unittest
import io
import mido
import numpy as np
from midi_studio import validar,exportar,importar,sintetizar

class TestMidiStudio(unittest.TestCase):
    def project(self):
        return {"tempo":500000,"compasso":[3,4],"notas":[{"inicio":0,"duracao":480,"nota":69,"velocidade":100,"canal":0},{"inicio":240,"duracao":480,"nota":72,"velocidade":80,"canal":1}]}
    def test_roundtrip(self):
        p=self.project();q,ignored=importar(exportar(p))
        self.assertEqual(q,validar(p));self.assertEqual(ignored,[])
    def test_tipo1_resolucao(self):
        f=mido.MidiFile(type=1,ticks_per_beat=960)
        f.add_track().append(mido.MetaMessage("set_tempo",tempo=600000))
        t=f.add_track();t.append(mido.Message("note_on",note=60,velocity=80,time=480));t.append(mido.Message("note_off",note=60,time=960))
        b=io.BytesIO();f.save(file=b)
        p,_=importar(b.getvalue());self.assertEqual(p["tempo"],600000);self.assertEqual(p["notas"][0]["inicio"],240);self.assertEqual(p["notas"][0]["duracao"],480)
    def test_tempo_variavel_rejeitado(self):
        f=mido.MidiFile();t=f.add_track();t.append(mido.MetaMessage("set_tempo",tempo=500000));t.append(mido.MetaMessage("set_tempo",tempo=400000,time=480))
        b=io.BytesIO();f.save(file=b)
        with self.assertRaises(ValueError):importar(b.getvalue())
    def test_sintese(self):
        p=self.project();p["notas"]=p["notas"][:1]
        for wave in ("seno","triangulo","serra"):
            y,m=sintetizar(p,wave);self.assertEqual(len(y),24000);self.assertLessEqual(np.max(np.abs(y)),.95)
            x=y[2400:21600];freq=np.argmax(np.abs(np.fft.rfft(x*np.hanning(len(x)))))*48000/len(x)
            self.assertLess(abs(freq-440),3)
    def test_limite_de_sintese(self):
        p={"notas":[{"inicio":0,"duracao":240000,"nota":n} for n in (60,62,64)]}
        with self.assertRaisesRegex(ValueError,"600 segundos"):sintetizar(p)
    def test_sintetizador_adsr_pan(self):
        from sintetizador import sintetizar,validar_patch
        p=validar({"notas":[{"inicio":0,"duracao":480,"nota":69,"velocidade":127}]})
        patch=validar_patch({"ataque_ms":50,"decay_ms":100,"sustain":.5,"release_ms":200,"balanco":-1})
        y,m=sintetizar(p,{"0":patch})
        self.assertEqual(y.shape,(33600,2))
        self.assertTrue(np.all(y[:,1]==0))
        self.assertGreater(np.max(np.abs(y[24000:30000,0])),.01)
        self.assertEqual(float(y[-1,0]),0)
        self.assertLess(np.sqrt(np.mean(y[:480,0]**2)),np.sqrt(np.mean(y[4800:5280,0]**2)))
        self.assertTrue(np.isfinite(y).all())
    def test_sintetizador_canais_filtro(self):
        from sintetizador import sintetizar,validar_patch
        p=validar({"notas":[{"inicio":0,"duracao":480,"nota":69,"canal":0},{"inicio":0,"duracao":480,"nota":81,"canal":1}]})
        y,_=sintetizar(p,{"0":{"balanco":-1},"1":{"balanco":1}})
        for i,target in enumerate((440,880)):
            x=y[2400:21600,i];freq=np.argmax(np.abs(np.fft.rfft(x*np.hanning(len(x)))))*48000/len(x)
            self.assertLess(abs(freq-target),3)
        z,_=sintetizar(p,{"0":{"balanco":-1,"cutoff_hz":40},"1":{"balanco":1}})
        self.assertLess(np.std(z[2400:21600,0]),np.std(y[2400:21600,0])*.1)
        for bad in ({"cutoff_hz":0},{"sustain":float("nan")},{"onda":"invalida"}):
            with self.assertRaises(ValueError):validar_patch(bad)
    def test_invalidos(self):
        for n in ({"inicio":-1,"duracao":480,"nota":60},{"inicio":0,"duracao":0,"nota":60},{"inicio":0,"duracao":1,"nota":128}):
            with self.assertRaises(ValueError):validar({"notas":[n]})
        p=self.project();p["notas"].append(p["notas"][0])
        with self.assertRaises(ValueError):validar(p)
        with self.assertRaises(ValueError):importar(b"invalid")
        with self.assertRaises(ValueError):sintetizar({"notas":[{"inicio":0,"duracao":480,"nota":36,"canal":9}]})
if __name__=="__main__":unittest.main()
