"""Instrumentos e vozes de cada música: divisão, correções da pessoa e o MCRF nas ondas."""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import instrumentos_r53 as I, ouvido_r53 as O, voz_r53 as V
from mcrf import acaso, familias, ondas


def canto(alto, brilho, s, vib=5.5, sr=16000):
    """Voz de mentira: pulsos com vibrato passando por ressonâncias fixas."""
    t = np.arange(int(s * sr)) / sr
    f = alto * 2 ** (.4 * np.sin(2 * np.pi * vib * t) / 12)
    fase = 2 * np.pi * np.cumsum(f) / sr
    y = sum(np.sin(k * fase) * np.exp(-((k * alto - c) / l) ** 2) for k in range(1, 30) for c, l in ((500 * brilho, 200), (1500 * brilho, 300), (2600 * brilho, 400)) if k * alto < 7500)
    return (y / np.abs(y).max() * .3).astype("f4")


class Base:
    def __init__(self, pasta):
        import sqlite3
        self.gerados, self.dados, self.app = Path(pasta), Path(pasta), mock.Mock()
        self._ondas = lambda: sqlite3.connect(Path(pasta) / "o.sqlite")
        with self._ondas() as c:
            c.execute("CREATE TABLE ondas(chave TEXT PRIMARY KEY, dados TEXT)")


class Dividir(unittest.TestCase):
    def test_dois_instrumentos_viram_duas_partes_e_troca_curta_nao(self):
        cl = list(I.NOMES)
        n = np.zeros((40, len(cl)))
        n[:20, cl.index("violao")] = n[20:, cl.index("guitarra")] = .9
        n[8, cl.index("violao")], n[8, cl.index("guitarra")] = 0, .9
        r = I.dividir(n, cl, np.full(40, -20.0), "guitar")
        self.assertEqual({a["classe"] for a in r}, {"violao", "guitarra"})
        self.assertTrue(all(len(a["trechos"]) == 1 for a in r))

    def test_certeza_baixa_fica_sem_nome(self):
        cl = list(I.NOMES)
        for rotulo, classe, nota, acha in (("guitar", "guitarra", .5, 1), ("other", "arcos", .46, 0), ("other", "arcos", .6, 1)):
            n = np.zeros((40, len(cl)))
            n[:, cl.index(classe)] = nota
            self.assertEqual(len(I.dividir(n, cl, np.full(40, -20.0), rotulo)), acha, (rotulo, nota))
        n = np.zeros((40, len(cl)))              # forte só num pedaço: a média cai e o nome não aparece
        n[:, cl.index("guitarra")] = np.r_[np.full(14, .7), np.full(26, .1)]
        self.assertEqual(I.dividir(n, cl, np.full(40, -20.0), "guitar"), [])

    def test_silencio_nao_inventa_instrumento(self):
        self.assertEqual(I.dividir(np.ones((10, len(I.NOMES))), list(I.NOMES), np.full(10, -90.0), "guitar"), [])


class Mcrf(unittest.TestCase):
    def test_mede_altura_e_vibrato(self):
        t = ondas.tabela(canto(220, 1, 4), [(0, 1.6), (1.6, 3.2)])
        self.assertTrue(np.allclose(t["altura"], 24, atol=.4))
        self.assertTrue(np.all((t["ritmo_vibrato"] > 4.5) & (t["ritmo_vibrato"] < 6.5)))
        self.assertTrue(np.all((t["vibrato"] > .1) & (t["vibrato"] < .5)))

    def test_acha_diferenca_plantada_e_nao_acha_no_acaso(self):
        r = acaso.rng(3)
        g = np.array(["a", "b"] * 20, object)
        cat = [{"nome": "voz", "valores": g}]
        x = r.normal(size=40)
        p = lambda v: familias.f4_subgrupos(cat, [{"nome": "x", "valores": v}], 199, acaso.rng(0))[0]["p"]
        self.assertLess(p(x + 2 * (g == "a")), .02)
        acasos = [p(r.normal(size=40)) for _ in range(40)]
        self.assertLessEqual(sum(q <= .05 for q in acasos), 6)

    def test_ouvido_junta_as_medidas_finas(self):
        e, c, vol = O.escutar(canto(220, 1, 4))
        self.assertEqual(e.shape[1], 1024 + 2 * len(ondas.MEDIDAS))
        self.assertEqual(O.instrumentos(e, c).shape, (len(vol), len(I.NOMES)))


    def test_diz_o_que_muda_entre_as_partes(self):
        ps = np.array([[k, k + 1.0] for k in range(24)])
        a = [{"classe": "voz1", "trechos": [[0, 10]]}, {"classe": "voz2", "trechos": [[12, 24]]}]      # de 10 a 12 ninguém canta
        t = {"altura": np.r_[np.full(12, 20.0), np.full(12, 30.0)] + acaso.rng(1).normal(size=24), "brilho": acaso.rng(2).normal(size=24)}
        self.assertEqual(I.Instrumentos._padroes(a, t, ps, {"voz1": "Voz 1", "voz2": "Voz 2"}), ["altura da nota: maior em Voz 2, menor em Voz 1"])


class Vozes(unittest.TestCase):
    def test_silencio_e_uma_voz(self):
        self.assertEqual(V.vozes(np.zeros(16000 * 5, "f4")), [])
        self.assertEqual(len(V.vozes(np.concatenate([np.r_[canto(a, 1, 3), np.zeros(9000, "f4")] for a in (180, 200, 220, 190)]))), 1)

    def retratos(self, semelhanca, n=40):
        """Duas pessoas que se revezam a cada 5 frases, com a semelhança pedida entre elas."""
        r = np.random.default_rng(1).normal(size=(n, 256)) * .004
        b = np.zeros(256)
        b[:2] = semelhanca, np.sqrt(1 - semelhanca ** 2)
        r += np.where((np.arange(n) // 5 % 2)[:, None] == 0, np.eye(256)[0], b)
        r /= np.linalg.norm(r, axis=1, keepdims=True)
        return r.astype("f4"), np.array([[i * 3.0, i * 3 + 1.6] for i in range(n)]), np.arange(n)

    def test_sozinho_so_divide_com_evidencia_muito_forte(self):
        for semelhanca, quantas in ((.3, 2), (.62, 1), (.8, 1)):
            with mock.patch.object(V, "janelas", lambda x: self.retratos(semelhanca)):
                self.assertEqual(len(V.vozes(None)), quantas, semelhanca)

    def test_correcao_da_pessoa_muda_a_exigencia_no_sentido_certo(self):
        with mock.patch.object(V, "janelas", lambda x: self.retratos(.62)):
            self.assertEqual([len(V.vozes(None, c)) for c in (.55, .7, .85)], [2, 1, 1])
        with mock.patch.object(V, "janelas", lambda x: self.retratos(.45)):
            self.assertEqual([len(V.vozes(None, c)) for c in (.55, .7, .85)], [2, 2, 1])

    def test_pessoa_diz_que_sao_duas(self):
        s = np.zeros(9000, "f4")
        x = np.concatenate([y for _ in range(3) for y in (canto(130, .8, 4), s, canto(330, 1.35, 4, 6.5), s)])
        v = V.vozes(x, quantas=2)
        self.assertEqual(len(v), 2)
        meio = [any(a < k * 4.5625 + 2 < b for a, b in v[k % 2]["trechos"]) for k in range(6)]
        self.assertTrue(all(meio), v)
        self.assertEqual(len(V.vozes(x, quantas=1)), 1)


class Correcoes(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.i = I.Instrumentos(Base(self.t.name))
        self.sha = "a" * 64
        self.j = {"products": [{"label": "vocals", "url": "/gerados/v.wav", "sha256": "b" * 64}]}
        self.i._job = lambda sha: self.j
        self.i._som = lambda url: np.zeros(16000, "f4") + .1

    def tearDown(self):
        self.t.cleanup()

    def achar(self, n):
        return [{"certeza": .9, "segundos": 9.0, "trechos": [[k * 10.0, k * 10 + 9.0]], "retrato": None} for k in range(n)] if n > 1 else []

    def pronto(self):
        for _ in range(100):
            r = self.i.ver(self.sha)
            if r["estado"] != "ouvindo":
                return r
            import time
            time.sleep(.05)

    def test_duas_vozes_viram_duas_faixas_e_a_pessoa_corrige(self):
        with mock.patch.object(V, "vozes", lambda x, corte, quantas=0: self.achar(quantas or 2)):
            r = self.pronto()
            self.assertEqual([p["nome"] for p in r["pistas"]], ["Voz 1", "Voz 2"])
            self.assertNotEqual(r["pistas"][0]["url"], r["pistas"][1]["url"])
            self.i.corrigir_voz({"sha": self.sha, "classe": "voz2", "nome": " Ana  Lima "})
            self.assertEqual([p["nome"] for p in self.pronto()["pistas"]], ["Voz 1", "Ana Lima"])
            self.i.corrigir_voz({"sha": self.sha, "quantas": 1})
            self.assertEqual([p["nome"] for p in self.pronto()["pistas"]], ["Voz"])
            self.assertGreater(self.i._corte(), .7)
            self.i.corrigir_voz({"sha": self.sha, "quantas": 3})
            self.assertEqual(len(self.pronto()["pistas"]), 3)
            self.assertLess(self.i._corte(), .7)
            with self.assertRaises(ValueError):
                self.i.corrigir_voz({"sha": self.sha, "quantas": 9})


if __name__ == "__main__":
    unittest.main()
