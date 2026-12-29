# -*- coding: utf-8 -*-
import hashlib
import time
import unittest

import numpy as np
import soundfile as sf

import lote_r53 as L
from estudio_r53 import medir
from test_biblioteca_r53 import Base, ffmpeg

SR = 48000


def limpa(seg=8):
    t = np.arange(seg * SR) / SR
    return (.5 * np.sin(2 * np.pi * 220 * t) + .3 * np.sin(2 * np.pi * 331 * t) + .1 * np.sin(2 * np.pi * 1250 * t)) * (.75 + .25 * np.sin(2 * np.pi * .5 * t))


class Lote(Base):
    def setUp(self):
        super().setUp()
        self.fora = self.raiz / "disco"
        self.fora.mkdir()
        self.post("lote/ajustes", {"destino": str(self.raiz / "saida")})

    def esperar(self):
        for _ in range(600):
            r = self.c.get("/api/r53/lote").json
            if r["estado"] in ("parado", "pausado"):
                return r
            time.sleep(.05)
        self.fail("não terminou")

    def test_fila_nivela_sem_tocar_no_original_e_sobrevive_a_arquivo_ruim(self):
        for n, g in (("baixa", .05), ("alta", .9)):
            sf.write(self.fora / f"{n}.wav", np.stack([limpa() * g] * 2, 1), SR)
        (self.fora / "ruim.mp3").write_bytes(b"nada")
        (self.fora / "nota.txt").write_text("x")
        antes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.fora.iterdir()}
        self.assertEqual(self.post("lote/pasta", {"pasta": str(self.fora)}).json, {"novos": 3, "fora": 0})
        self.assertEqual(self.post("lote/pasta", {"pasta": str(self.fora)}).json["novos"], 0)
        self.post("lote/ajustes", {"restaurar": False, "nivelar": True, "modo": "entre", "alvo": -16})
        self.assertEqual(self.post("lote/comando", {"acao": "comecar"}).status_code, 200)
        r = self.esperar()
        est = {x["nome"]: x for x in r["itens"]}
        self.assertEqual([est[n]["estado"] for n in ("alta.wav", "baixa.wav", "ruim.mp3")], ["pronto", "pronto", "erro"])
        for n in ("alta", "baixa"):
            m = medir(ffmpeg(), self.raiz / "saida" / f"{n}.wav")
            self.assertAlmostEqual(m["lufs"], -16, delta=.6)
            self.assertLessEqual(m["pico"], -.9)
        self.assertEqual(antes, {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.fora.iterdir()})
        self.assertFalse(list((self.raiz / "saida").glob(".orfeu*")))
        self.assertFalse(list(self.raiz.rglob("meio_*")))
        # repetir não sobrescreve; a biblioteca não recebe música de fora
        self.assertNotIn("alta", str(self.c.get("/api/r53/biblioteca").json["trabalhos"]))

    def test_restauro_refaz_pico_tira_estalo_e_fica_alinhado(self):
        b = limpa()
        x = np.clip(b, -.45, .45)
        est = np.random.default_rng(1).choice(np.arange(SR, 7 * SR), 60, replace=False)
        x[est] += .5
        sf.write(self.fora / "v.wav", np.stack([x] * 2, 1), SR, subtype="FLOAT")
        lote = self.app.extensions["biblioteca_r53"].lote
        lote.adicionar([str(self.fora / "v.wav")])
        item = lote.itens[0]
        a = L.ajustes({"intensidade": .5})
        o, n = lote._par(item, 2, 4, a)
        c = b[2 * SR:2 * SR + len(o)]
        erro = lambda v: float(np.sqrt(np.mean((v[:, 0] - c) ** 2)))
        self.assertLess(erro(n), erro(o) * .75)
        d = self.post("lote/detalhe", {"id": item["id"]}).json
        self.assertGreater(max(map(abs, d["refeito"])), .5)
        self.assertGreater(d["cortados"], 0)
        self.assertEqual(len(d["original"]), len(d["refeito"]))
        e = self.post("lote/escuta", {"id": item["id"], "inicio": 3}).json
        self.assertTrue(all(self.c.get(e[k]).status_code in (200, 404) for k in ("original", "refeito", "diferenca")))

    def test_pausar_cancelar_lista_e_retomada(self):
        for i in range(3):
            sf.write(self.fora / f"m{i}.wav", limpa(4) * .3, SR)
        (self.fora / "l.txt").write_text("#EXTM3U\n" + "\n".join(str(self.fora / f"m{i}.wav") for i in range(3)) + "\nC:\\nada.mp3", "utf-8")
        with (self.fora / "l.txt").open("rb") as f:
            r = self.post("lote/enviar", data={"arquivo": (f, "l.txt"), "lista": "1"}, content_type="multipart/form-data")
        self.assertEqual(r.json, {"novos": 3, "fora": 1})
        self.post("lote/comando", {"acao": "comecar"})
        self.post("lote/comando", {"acao": "pausar"})
        r = self.esperar()
        self.assertEqual(r["estado"], "pausado")
        ao_mesmo_tempo = self.app.extensions["biblioteca_r53"].lote._ajuste("simultaneos", 1)
        self.assertLess(ao_mesmo_tempo, 3)
        self.assertLessEqual(r["prontos"], ao_mesmo_tempo)       # termina as que estavam no meio e para
        novo = L.Lote(self.app.extensions["biblioteca_r53"], self.app.extensions["biblioteca_r53"].estudio)
        self.assertEqual(len(novo.itens), 3)
        self.post("lote/comando", {"acao": "comecar"})
        self.post("lote/comando", {"acao": "cancelar"})
        r = self.esperar()
        self.assertEqual(r["estado"], "parado")
        self.assertFalse([x for x in r["itens"] if x["estado"] in ("erro", "andando")])

    def test_som_sem_corte_nao_muda_e_pedacos_emendam(self):
        b = np.stack([limpa(25)] * 2, 1).astype("f4")
        self.assertEqual(L.refazer_picos(b, float(np.quantile(np.abs(b), .998)))[1], 0)
        x = np.clip(b, -.5, .5)
        sf.write(self.fora / "c.wav", x, SR, subtype="FLOAT")
        lote = self.app.extensions["biblioteca_r53"].lote
        y = np.frombuffer(b"".join(lote._refeito(self.fora / "c.wav", {})), "<f4").reshape(-1, 2)
        self.assertEqual(len(y), len(x))
        np.testing.assert_allclose(y, L.refazer_picos(x, lote._topo(self.fora / "c.wav"))[0], atol=2e-3)

    def test_ajuste_invalido(self):
        for d in ({"alvo": 5}, {"modo": "x"}, {"intensidade": True}, {"picos": 1}):
            self.assertEqual(self.post("lote/ajustes", d).status_code, 422)
        self.assertEqual(self.post("lote/comando", {"acao": "comecar"}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
