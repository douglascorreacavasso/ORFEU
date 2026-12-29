# -*- coding: utf-8 -*-
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf

import estudio_r53 as E
import fila
from test_biblioteca_r53 import Base, ffmpeg


def musica(p, seg=6, sr=48000):
    t = np.arange(seg * sr) / sr
    x = np.stack([.2 * np.sin(2 * np.pi * 110 * t) + .1 * np.sin(2 * np.pi * 3000 * t), .2 * np.sin(2 * np.pi * 110 * t)], 1)
    sf.write(p, x.astype("f4"), sr)


class Estudio(Base):
    def setUp(self):
        super().setUp()
        self.p = self.raiz / "gerados" / "base.wav"
        musica(self.p)

    def job(self, r):
        self.assertEqual(r.status_code, 200, r.json)
        for _ in range(300):
            j = fila.estado(r.json["job"]) if hasattr(fila, "estado") else fila._jobs[r.json["job"]]
            if j["estado"] not in ("fila", "rodando"):
                return j
            time.sleep(.05)
        self.fail("não terminou")

    def test_medidas_e_master_respeitam_o_teto(self):
        antes = self.p.read_bytes()
        m = self.post("estudio/medidas", {"url": "/gerados/base.wav"}).json
        self.assertAlmostEqual(m["duracao"], 6, delta=.05)
        self.assertEqual(len(m["espectro"][0]), 128)
        etapas = [dict(tipo="eq", params=dict(bandas=[dict(tipo="sino", hz=110, db=6, q=1), dict(tipo="agudo", hz=8000, db=2, q=.7)])),
                  dict(tipo="compressor", params=dict(limiar=-20, razao=3)), dict(tipo="dinamico", params={}), dict(tipo="saturacao", params=dict(quanto=20)),
                  dict(tipo="excitador", params=dict(quanto=20)), dict(tipo="largura", params=dict(largura=28, mono=120)), dict(tipo="limitador", params=dict(ganho=12, teto=-1))]
        r = self.post("estudio/master", {"url": "/gerados/base.wav", "etapas": etapas, "nome": "M"})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertLessEqual(r.json["medidas"]["pico"], -.9)
        self.assertGreater(r.json["medidas"]["lufs"], m["lufs"])
        self.assertEqual(self.p.read_bytes(), antes)
        x, _ = sf.read(self.raiz / r.json["url"].lstrip("/"))
        self.assertAlmostEqual(len(x) / 48000, 6, delta=.03)
        for e in etapas:        # cada etapa sozinha também funciona
            self.assertEqual(self.post("estudio/master", {"url": "/gerados/base.wav", "etapas": [e], "previa": True, "inicio": 1}).status_code, 200, e)

    def test_master_recusa_ajuste_invalido(self):
        for e in ({"tipo": "x"}, {"tipo": "compressor", "params": {"razao": 99}}, {"tipo": "eq", "params": {"bandas": [{"hz": "1;rm"}]}}):
            self.assertEqual(self.post("estudio/master", {"url": "/gerados/base.wav", "etapas": [e]}).status_code, 422)

    def test_exportar_nao_sobrescreve(self):
        pasta = self.raiz / "saida"
        corpo = {"nome": "A/B", "pasta": str(pasta), "itens": [{"url": "/gerados/base.wav"}], "tags": {"titulo": "Desespero", "artista": "ORFEU"},
                 "formatos": [dict(tipo="wav", qualidade=24, taxa=48000), dict(tipo="flac", qualidade=24, taxa=44100), dict(tipo="mp3", qualidade=320, taxa=48000)]}
        for _ in range(2):
            j = self.job(self.post("estudio/exportar", corpo))
            self.assertEqual(j["estado"], "ok", j)
        self.assertEqual(len(list(pasta.iterdir())), 6)
        self.assertEqual(sf.info(str(pasta / "A B.flac")).subtype, "PCM_24")
        self.assertEqual(sf.info(str(pasta / "A B.flac")).samplerate, 44100)
        self.assertEqual(self.post("estudio/exportar", {**corpo, "pasta": "relativa"}).status_code, 422)

    def test_separar_guarda_e_reaproveita(self):
        self.assertEqual(self.post("estudio/separar", {"url": "/gerados/base.wav"}).status_code, 422)
        vezes = []

        def falso(fonte, trabalho, pistas, avisar):
            vezes.append(1)
            avisar(0, 1)
            r = {}
            for i, n in enumerate(pistas):
                r[n] = Path(trabalho) / (n + ".wav")
                sf.write(r[n], np.full((44100, 2), .1 * (i < 3), "f4"), 44100)
            return r
        self.app.extensions["r15_pipeline"] = SimpleNamespace(adapter=object())
        self.r._separar_pistas = falso
        j = self.job(self.post("estudio/separar", {"url": "/gerados/base.wav"}))
        self.assertEqual([x["vazia"] for x in j["resultado"]["pistas"]], [False] * 3 + [True] * 3)
        self.assertEqual(len(self.post("estudio/separar", {"url": "/gerados/base.wav"}).json["pistas"]), 6)
        self.assertEqual(len(vezes), 1)


if __name__ == "__main__":
    unittest.main()
