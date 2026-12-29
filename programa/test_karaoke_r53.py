# -*- coding: utf-8 -*-
import json
import re
import subprocess
import unittest
from unittest import mock

import numpy as np
import soundfile as sf

import karaoke_r53 as K
from test_biblioteca_r53 import ffmpeg
from test_estudio_r53 import Estudio as BaseEstudio

LINHAS = [{"inicio": .5, "fim": 1.5, "texto": "Desespero!"}, {"inicio": 1.6, "fim": 2.6, "texto": "Me {consumindo}"}]


class Karaoke(BaseEstudio):
    # os testes da classe de base já rodam no arquivo deles
    test_medidas_e_master_respeitam_o_teto = None

    def _video(self, **k):
        return self.job(self.post("estudio/video", {"url": "/gerados/base.wav", "linhas": LINHAS, "formato": "16:9", "altura": 720, "fps": 25, "fundo": "preto", "fonte": "Arial",
                                                     "duracao": 3, "pasta": str(self.raiz / "saida"), "nome": "Teste", **k}))

    def test_frase_longa_encolhe_e_curta_fica_do_tamanho_da_previa(self):
        from karaoke_r53 import encolher
        self.assertEqual(encolher("Me consumindo"), 1)
        self.assertLess(encolher("Desesperooooooooooooooooooo!"), .7)
        self.assertEqual(encolher("a " * 150), .4)

    def test_legenda_pinta_no_tempo_e_mostra_a_proxima(self):
        t = K.legenda(LINHAS, 1920, 1080, "Arial", "&H00B0F500", "&H00FFFFFF")
        ev = [x for x in t.splitlines() if x.startswith("Dialogue")]
        self.assertEqual(len(ev), 2)
        self.assertIn("0:00:00.00,0:00:01.60", ev[0])
        self.assertIn(r"\k50}{\kf100}Desespero!", ev[0])
        self.assertIn("consumindo", ev[0])
        self.assertEqual(sum(int(x) for x in re.findall(r"\\kf(\d+)", ev[1])), 100)
        self.assertNotIn("{consumindo}", t)
        with self.assertRaises(ValueError):
            K.legenda([], 1920, 1080, "Arial", "", "")

    def test_tamanhos(self):
        self.assertEqual([K.tamanho("16:9", a) for a in K.ALTURAS], [(1280, 720), (1920, 1080), (3840, 2160), (7680, 4320)])
        self.assertEqual(K.tamanho("9:16", 1080), (1080, 1920))

    def test_video_sai_com_letra_som_e_nome_livre(self):
        a, b = self._video(), self._video(sem_audio=True)
        self.assertEqual((a["estado"], b["estado"]), ("ok", "ok"), (a, b))
        ps = [self.raiz / "saida" / x["resultado"]["arquivos"][0]["arquivo"] for x in (a, b)]
        self.assertEqual([p.name for p in ps], ["Teste - karaokê.mp4", "Teste - karaokê (2).mp4"])
        inf = [subprocess.run([ffmpeg(), "-hide_banner", "-i", str(p)], capture_output=True, text=True, errors="replace").stderr for p in ps]
        self.assertIn("1280x720", inf[0])
        self.assertIn("Audio: aac", inf[0])
        self.assertNotIn("Audio:", inf[1])
        q = subprocess.run([ffmpeg(), "-v", "error", "-ss", "1.4", "-i", str(ps[0]), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        im = np.frombuffer(q, "u1").reshape(720, 1280, 3).astype(int)
        verde, branco = ((im[..., 1] > 180) & (im[..., 0] < 90)).sum(), (im.min(-1) > 220).sum()
        self.assertGreater(verde, 500)
        self.assertGreater(branco, 500)

    def test_opcoes_invalidas(self):
        for k in ({"altura": 999}, {"fundo": "x"}, {"fonte": "Arial,evil"}, {"linhas": []}, {"cor_ativa": "red"}):
            r = self.post("estudio/video", {"url": "/gerados/base.wav", "linhas": LINHAS, "formato": "16:9", "altura": 720, "fps": 25, "fundo": "preto", "fonte": "Arial", "duracao": 3, **k})
            self.assertEqual(r.status_code, 422, k)

    def test_tom_e_velocidade(self):
        r = self.post("estudio/transpor", {"url": "/gerados/base.wav", "tom": 12, "velocidade": 1.5}).json
        x, sr = sf.read(str(self.raiz / "gerados" / r["url"].rsplit("/", 1)[1]))
        self.assertAlmostEqual(len(x) / sr, 4, delta=.1)
        y = np.abs(np.fft.rfft(x[sr:3 * sr, 1]))
        self.assertAlmostEqual(np.argmax(y) / 2, 220, delta=3)
        self.assertEqual(self.post("estudio/transpor", {"url": "/gerados/base.wav", "tom": 0}).json["url"], "/gerados/base.wav")

    def test_mixar_reaproveita_a_mesma_mesa(self):
        import arranjo
        f = arranjo.fonte(self.raiz / "gerados", "/gerados/base.wav")
        proj = {"titulo": "x", "pistas": [{"id": "a", "nome": "A", "ganho_db": 0, "balanco": 0, "mudo": False, "solo": False, "bus": "master", "fx": [], "automacao": {}}],
                "clips": [{"id": "c", "pista": "a", "nome": "A", "url": f["url"], "identidade": f["identidade"], "inicio_ms": 0, "recorte_ms": 0, "duracao_ms": f["duracao_ms"], "fade_in_ms": 0, "fade_out_ms": 0, "ganho_db": 0, "warp": []}],
                "buses": [{"id": "master", "nome": "Master", "ganho_db": -6, "balanco": 0, "fx": []}], "tail_ms": 0}
        a = self.post("estudio/mixar", {"projeto": proj})
        self.assertEqual(a.status_code, 200, a.json)
        with mock.patch("arranjo.renderizar", side_effect=AssertionError("refez")):
            self.assertEqual(self.post("estudio/mixar", {"projeto": proj}).json, a.json)
        m = self.post("estudio/master", {"url": a.json["url"], "etapas": [], "previa": True, "inteira": True}).json
        self.assertAlmostEqual(m["medidas"]["duracao"], 6, delta=.05)
        self.assertEqual(self.c.get("/api/r53/onda?url=" + m["url"]).status_code, 200)


for _n in dir(BaseEstudio):          # não repete aqui os testes herdados
    if _n.startswith("test_") and _n not in Karaoke.__dict__:
        setattr(Karaoke, _n, None)
del BaseEstudio

if __name__ == "__main__":
    unittest.main()
