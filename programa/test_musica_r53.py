# -*- coding: utf-8 -*-
import unittest

import numpy as np
import soundfile as sf

import musica_r53 as M
from test_biblioteca_r53 import Base, fala, ffmpeg

SR = M.SR


def tom(seg, hz=220):
    t = np.arange(int(seg * SR)) / SR
    return np.repeat((0.3 * np.sin(2 * np.pi * hz * t)).astype("float32")[:, None], 2, 1)


def altura(x):
    y = x[:, 0] * np.hanning(len(x))
    return np.argmax(np.abs(np.fft.rfft(y, 1 << 18))) * SR / (1 << 18)


class Edicoes(unittest.TestCase):
    def test_palavra_muda_so_o_trecho(self):
        x = tom(4)
        y = M.editar_palavra(x, 1, 2, 1.5, 2, [[0, 1], [1, .3]], ffmpeg())
        self.assertAlmostEqual(len(y) / SR, 4.5, places=3)
        self.assertTrue(np.array_equal(y[:SR], x[:SR]))
        self.assertTrue(np.array_equal(y[-2 * SR:], x[-2 * SR:]))
        self.assertAlmostEqual(altura(y[int(1.3 * SR):int(2.2 * SR)]), 220 * 2 ** (2 / 12), delta=3)
        self.assertLess(np.abs(y[int(2.4 * SR):int(2.45 * SR)]).max(), .5 * np.abs(y[int(1.1 * SR):int(1.2 * SR)]).max())

    def test_limites(self):
        for args in ((1, 1.01, 1, 0), (1, 2, 9, 0), (1, 2, 1, 12), (-1, 1, 2, 0), (3, 9, 6, 0)):
            with self.assertRaises(ValueError):
                M.editar_palavra(tom(4), *args, None, ffmpeg())

    def test_ampliar_mantem_andamento_e_o_resto(self):
        x = np.concatenate([tom(2, 220), tom(4, 330), tom(2, 440)])
        y, extra = M.ampliar(x, 2, 6, 10)
        self.assertAlmostEqual(extra, 10, places=3)
        self.assertAlmostEqual(len(y) / SR, 18, places=3)
        self.assertTrue(np.array_equal(y[:6 * SR], x[:6 * SR]))
        self.assertTrue(np.array_equal(y[-2 * SR:], x[-2 * SR:]))
        self.assertAlmostEqual(altura(y[7 * SR:15 * SR]), 330, delta=2)
        self.assertLess(np.abs(np.diff(y[:, 0])).max(), .05)          # sem estalo nas emendas

    def test_ampliar_em_compassos_inteiros(self):
        _, extra = M.ampliar(tom(12), 2, 10, 7, bpm=120)
        self.assertAlmostEqual(extra, 8, places=3)                    # compasso de 2 s


    def test_esticar_mantem_o_tom_e_o_resto(self):
        x = np.concatenate([tom(2, 220), tom(4, 330), tom(2, 440)])
        y, extra = M.esticar(x, 2, 6, 2, ffmpeg())
        self.assertAlmostEqual(len(y) / SR, 10, places=3)
        self.assertAlmostEqual(altura(y[3 * SR:7 * SR]), 330, delta=3)
        self.assertTrue(np.array_equal(y[-2 * SR:], x[-2 * SR:]))
        with self.assertRaises(ValueError):
            M.esticar(x, 2, 6, 9, ffmpeg())


class Rotas(Base):
    def test_ampliar_sem_deslocar_mantem_a_duracao(self):
        url = self.som("base", ["musica"])
        sf.write(self.raiz / url.lstrip("/"), fala(6), 24000)
        d = {"url": url, "inicio": 1, "fim": 2.5, "acrescentar": 1.5, "deslocar": False}
        self.assertAlmostEqual(self.post("musica/ampliar", d).get_json()["duracao"], 6, places=2)
        self.assertEqual(self.post("musica/ampliar", d | {"acrescentar": 60}).status_code, 422)

    def test_recortes_viram_uma_referencia(self):
        url = self.som("base", ["musica"])
        r = self.post("musica/recorte", {"recortes": [{"url": url, "inicio": 0, "fim": 1}, {"url": url, "inicio": .5, "fim": 1.5}]}).get_json()
        self.assertAlmostEqual(sf.info(self.raiz / r["url"].lstrip("/")).duration, 2, places=2)
        self.assertEqual(self.post("musica/recorte", {"recortes": []}).status_code, 422)

    def test_onda_de_um_pedaco(self):
        url = self.som("base", ["musica"])
        d = self.c.get("/api/r53/onda?n=50&inicio=0.5&fim=1&url=" + url).get_json()
        self.assertAlmostEqual(d["duracao"], .5, places=1)
        self.assertEqual(len(d["picos"]), 50)

    def test_composicao_vai_e_volta(self):
        i = self.post("musica", {"projeto": {"titulo": "Desespero", "letra": "a\nb"}}).get_json()["id"]
        self.assertEqual(self.c.get("/api/r53/musica?id=" + i).get_json()["projeto"]["letra"], "a\nb")
        self.assertEqual([x["titulo"] for x in self.c.get("/api/r53/musicas").get_json()["itens"]], ["Desespero"])
        self.assertEqual(self.post("musica", {"projeto": {"titulo": " "}}).status_code, 422)
        self.assertEqual(self.post("musica", {"projeto": {"titulo": "x", "id": "../a"}}).status_code, 422)

    def test_previa_fica_fora_da_biblioteca_e_aplicar_cria_versao_com_letra(self):
        url = self.som("base", ["musica"])
        d = {"url": url, "inicio": .5, "fim": 1, "segundos": .8, "semitons": 1, "nome": "Base, palavra", "letra": "oi"}
        r = self.post("musica/palavra", d | {"previa": True}).get_json()
        self.assertEqual(len(self.c.get("/api/r53/biblioteca").get_json()["trabalhos"]), 1)
        self.assertTrue((self.raiz / r["url"].lstrip("/")).is_file())
        r = self.post("musica/palavra", d).get_json()
        self.assertAlmostEqual(r["muda"], .3, places=2)
        self.assertEqual({x["nome"] for x in self.c.get("/api/r53/biblioteca").get_json()["trabalhos"]}, {"base", "Base, palavra"})
        self.assertEqual(self.c.get("/api/r53/letra?url=" + r["url"]).get_json()["letra"], "oi")

    def test_dueto_usa_amostras_reais(self):
        a, b = self.som("a", ["musica"]), self.som("b", ["musica"])
        r = self.post("musica/dueto", {"vozes": [a, b]}).get_json()
        x, sr = sf.read(self.raiz / r["url"].lstrip("/"))
        self.assertAlmostEqual(len(x) / sr, 6, delta=.1)
        self.assertEqual(self.post("musica/dueto", {"vozes": ["/etc/passwd"]}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
