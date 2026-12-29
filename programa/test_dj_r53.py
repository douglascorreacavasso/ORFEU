# -*- coding: utf-8 -*-
import io
import unittest

import numpy as np
import soundfile as sf

import dj_r53 as D
from test_biblioteca_r53 import Base


def musica(bpm, zero, compassos=24, raiz=0, sr=22050):
    """Bumbo, caixa, chimbal e acordes maiores; a segunda metade é mais cheia."""
    r, T = np.random.default_rng(3), 60 / bpm
    x = np.zeros(int((zero + compassos * 4 * T + .5) * sr))

    def por(t, s):
        i = int(t * sr)
        s = s[:max(0, len(x) - i)]
        x[i:i + len(s)] += s
    a = np.arange(int(.18 * sr)) / sr
    bumbo = np.sin(2 * np.pi * (50 * a + 6 * (1 - np.exp(-a * 40)))) * np.exp(-a * 18)
    caixa = r.standard_normal(2600) * np.exp(-np.arange(2600) / 700) * .5
    chimbal = np.diff(r.standard_normal(1200), prepend=0) * np.exp(-np.arange(1200) / 200) * .15
    for c in range(compassos):
        t, cheio, u = zero + c * 4 * T, c >= compassos // 2, np.arange(int(4 * T * sr)) / sr
        for k in range(4):
            por(t + k * T, bumbo * (1 if k % 2 == 0 else .8))
            if cheio and k % 2:
                por(t + k * T, caixa)
            por(t + k * T, chimbal)
        ac = ((0, 4, 7), (5, 9, 12), (7, 11, 14), (0, 4, 7))[c % 4]
        por(t, sum(np.sin(2 * np.pi * 261.63 * 2 ** ((raiz + n) / 12) * u) for n in ac) * .12 * (1 if cheio else .5))
    return x.astype("f4") * .5


class Medidas(unittest.TestCase):
    def test_andamento_primeira_batida_e_tom(self):
        for bpm, zero, raiz, casa in ((124, .31, 0, "8B"), (98.6, 1.1, 4, "12B"), (133, .05, 2, "10B")):
            r = D.analisar(musica(bpm, zero, raiz=raiz))
            self.assertAlmostEqual(r["bpm"], bpm, delta=.05)
            T = 60 / bpm
            e = (r["zero"] - zero) / T % 4
            self.assertLess(min(e, 4 - e), .04)
            self.assertEqual(r["tom"]["camelot"], casa)
        self.assertEqual(r["partes"][0], {**r["partes"][0], "nome": "Intro", "batida": 0})
        self.assertIn(48, [p["batida"] for p in r["partes"]])

    def test_roda_de_tons(self):
        self.assertEqual([D.camelot(k, m) for k, m in ((0, True), (9, False), (7, True), (4, False), (8, True), (11, True))], ["8B", "8A", "9B", "9A", "4B", "1B"])

    def test_silencio_nao_vira_musica(self):
        with self.assertRaises(ValueError):
            D.analisar(np.zeros(22050 * 5, "f4"))
        self.assertEqual(D.analisar(np.random.default_rng(1).standard_normal(22050).astype("f4"))["bpm"], 120)

    def test_sons_prontos(self):
        for n in D.SONS:
            x = D.fazer_som(n)
            self.assertTrue(np.isfinite(x).all() and .7 < np.abs(x).max() <= .81 and abs(x[-1]) < .01, n)


class Mesa(Base):
    def fonte(self, bpm=120):
        p = self.raiz / "gerados" / "faixa.wav"
        sf.write(p, musica(bpm, .2, 8), 22050)
        return "/gerados/faixa.wav"

    def certo(self, rota, corpo):
        r = self.post(rota, corpo)
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def test_fonte_no_andamento_do_set_sem_tocar_no_original(self):
        u = self.fonte()
        antes = (self.raiz / "gerados" / "faixa.wav").read_bytes()
        self.assertAlmostEqual(self.certo("dj/analise", {"url": u})["bpm"], 120, delta=.05)
        a = self.certo("dj/preparar", {"url": u, "velocidade": 1.25})
        b = self.certo("dj/preparar", {"url": u, "velocidade": 1.25, "manter": False})
        o = sf.info(str(self.raiz / "gerados" / "faixa.wav")).duration
        for r in (a, b):
            i = sf.info(str(self.raiz / r["url"][1:]))
            self.assertEqual((i.samplerate, i.channels, i.subtype), (48000, 2, "PCM_16"))
            self.assertAlmostEqual(i.duration, o / 1.25, delta=.06)
            self.assertAlmostEqual(r["duracao"], i.duration, delta=.001)
        # um segura o tom, o outro sobe junto
        tom = [D.analisar(sf.read(str(self.raiz / r["url"][1:]))[0].mean(1)[::2][:22050 * 12].astype("f4"))["tom"]["nota"] for r in (a, b)]
        self.assertNotEqual(tom[0], tom[1])
        self.assertEqual(self.post("dj/preparar", {"url": u, "velocidade": 9}).status_code, 422)
        self.assertEqual(self.post("dj/preparar", {"url": u, "parte": "vocals"}).status_code, 422)
        self.assertEqual((self.raiz / "gerados" / "faixa.wav").read_bytes(), antes)

    def test_guardar_abrir_e_apagar_set(self):
        s = {"titulo": "Maré noturna", "fontes": [{"nome": "Maré alta", "url": self.fonte()}], "versoes": [], "gravacoes": []}
        i = self.certo("dj/salvar", {"set": s})["id"]
        self.assertEqual(self.certo("dj/abrir", {"id": i})["set"], s)
        self.assertEqual([x["titulo"] for x in self.c.get("/api/r53/dj").get_json()["sets"]], ["Maré noturna"])
        self.certo("dj/apagar", {"id": i})
        self.assertEqual(self.c.get("/api/r53/dj").get_json()["sets"], [])
        self.assertEqual(self.post("dj/abrir", {"id": "../x"}).status_code, 422)
        self.assertEqual(self.post("dj/salvar", {"set": {"titulo": ""}}).status_code, 422)

    def test_gravacao_do_set_vai_para_a_biblioteca_e_mistura_nao(self):
        def som():
            b = io.BytesIO()
            sf.write(b, np.zeros((48000, 2)) + .1, 48000, format="WAV", subtype="PCM_16")
            b.seek(0)
            return b
        r = self.post("dj/gravacao", data={"arquivo": (som(), "a.wav"), "nome": "Noite"}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        t = self.c.get("/api/r53/biblioteca").get_json()["trabalhos"]
        self.assertEqual([(x["nome"], x["tipo"]) for x in t], [("Noite", "Set de DJ")])
        r = self.post("dj/render", data={"arquivo": (som(), "a.wav")}, content_type="multipart/form-data")
        self.assertTrue(r.get_json()["url"].startswith("/gerados/previas_r53/previa_"))
        self.assertEqual(len(self.c.get("/api/r53/biblioteca").get_json()["trabalhos"]), 1)


if __name__ == "__main__":
    unittest.main()
