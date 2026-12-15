import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from qualidade_sonora import medir, processar, registrar


class TestQualidade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.ff = imageio_ffmpeg.get_ffmpeg_exe()
        self.sr = 48000

    def tom(self, nome, amplitudes):
        x = np.concatenate([a*np.sin(2*np.pi*440*np.arange(self.sr*5)/self.sr) for a in amplitudes])
        p = self.p/nome
        sf.write(p, np.column_stack((x, x*.8)), self.sr, subtype="PCM_24")
        return p

    def test_faixas_distintas_mesmo_alvo(self):
        for i, a in enumerate((.025, .12, .5)):
            src = self.tom(f"a{i}.wav", [a])
            original = src.read_bytes()
            dst = self.p/f"out{i}.flac"
            r = processar(self.ff, src, dst, alvo=-18)
            self.assertAlmostEqual(r["depois"]["lufs"], -18, delta=.5)
            self.assertLessEqual(r["depois"]["true_peak"], -1.5)
            self.assertEqual(sf.info(dst).samplerate, self.sr)
            self.assertEqual(src.read_bytes(), original)

    def test_nivelamento_interno(self):
        src = self.tom("vary.wav", [.04, .5, .04])
        def contraste(path):
            y, sr = sf.read(path)
            return 20*np.log10(np.std(y[6*sr:9*sr, 0])/np.std(y[1*sr:4*sr, 0]))
        fix = self.p/"fixed.wav"
        dyn = self.p/"dyn.wav"
        processar(self.ff, src, fix, alvo=-18)
        r = processar(self.ff, src, dyn, modo="nivelar", alvo=-18)
        self.assertAlmostEqual(contraste(src), contraste(fix), delta=.1)
        self.assertLess(contraste(dyn), contraste(src)-6)
        self.assertEqual(sf.info(dyn).frames, sf.info(src).frames)
        self.assertLessEqual(r["depois"]["true_peak"], -1.5)
        forte = self.p/"forte.wav"
        processar(self.ff, src, forte, modo="nivelar_forte", alvo=-18)
        self.assertLess(abs(contraste(forte)), 2)
        print("contraste dB", round(contraste(src), 2), "->", round(contraste(dyn), 2), "->", round(contraste(forte), 2))

    def test_silencio(self):
        src = self.tom("silent.wav", [0])
        dst = self.p/"out.wav"
        r = processar(self.ff, src, dst, modo="nivelar")
        self.assertIsNone(r["depois"]["lufs"])
        self.assertFalse(np.any(sf.read(dst)[0]))
        self.assertTrue(r["avisos"])

    def test_pico_impede_alvo(self):
        src = self.tom("peak.wav", [.05])
        y, sr = sf.read(src)
        y[sr, :] = .95
        sf.write(src, y, sr, subtype="PCM_24")
        dst = self.p/"out.mp3"
        r = processar(self.ff, src, dst, alvo=-8, teto=-3)
        self.assertLessEqual(r["depois"]["true_peak"], -2.95)
        self.assertTrue(r["avisos"])

    def test_parametros_invalidos(self):
        src = self.tom("a.wav", [.1])
        for kwargs in ({"alvo":float("nan")}, {"modo":"inventado"}, {"teto":0}, {"perfil":"x"}):
            with self.assertRaises(ValueError):
                processar(self.ff, src, self.p/"out.wav", **kwargs)
        self.assertFalse((self.p/"out.wav").exists())
        with self.assertRaises(ValueError):
            processar(self.ff, src, src)

    def test_api_importacao_identica_e_processamento(self):
        from flask import Flask
        import io
        src = self.tom("src.wav", [.05])
        app = Flask(__name__)
        cadas = []
        registrar(app, lambda u: self.p/Path(u).name, self.p, lambda:self.ff,
                  lambda *args, **kwargs: cadas.append(args))
        c = app.test_client()
        original = src.read_bytes()
        r = c.post("/api/qualidade/importar", data={"arquivo":(io.BytesIO(original), "src.wav")})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual((self.p/Path(r.json["url"]).name).read_bytes(), original)
        url = r.json["url"]
        r = c.post("/api/qualidade/processar", json={"url":url,"perfil":"hifi","formato":"wav"})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(len(cadas), 2)
        r = c.post("/api/qualidade/processar", json={"url":url,"modo":"x"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(len(cadas), 2)
        r = c.post("/api/qualidade/importar", data={"arquivo":(io.BytesIO(b"bad"), "bad.wav")})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(len(cadas), 2)

if __name__ == "__main__":
    unittest.main()
