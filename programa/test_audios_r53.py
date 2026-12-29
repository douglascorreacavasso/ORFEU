# -*- coding: utf-8 -*-
import time
import unittest
from unittest import mock

import numpy as np
import soundfile as sf

import audios_r53 as A
from test_biblioteca_r53 import Base


def projeto(**k):
    f = lambda i, t, v, a, b, m=(): {"id": i, "texto": t, "vozes": v, "inicio": a, "fim": b, "marcas": list(m)}
    return {"titulo": "Café de inverno", "perfil": "Propaganda", "automatica": True, "aprender": False,
            "vozes": [{"id": "V1", "nome": "Lia", "fonte": "piper:a"}, {"id": "V2", "nome": "Caio", "fonte": "piper:b", "tom": -2}],
            "falas": [f("s1", "Lá fora está frio. Já passou o café?", ["V1"], 0, 4), f("s2", "Já. Sente o aroma?", ["V2"], 3.5, 6),
                      f("s3", "Café de inverno.", ["V1"], 6, 8), f("s4", "Juntos.", ["V1", "V2"], 8, 9)], **k}


class Contas(unittest.TestCase):
    V = {"id": "V1", "nome": "Lia"}

    def fala(self, t, *m):
        return {"id": "s1", "texto": t, "vozes": ["V1"], "inicio": 0, "fim": 4, "marcas": [dict(tipo=a, valor=b, de=c, ate=d) for a, b, c, d in m]}

    def test_marcacoes_so_mudam_o_trecho_marcado(self):
        t = "Já passou o café"
        p = A.pedacos(self.fala(t, ("volume", 6, 12, 16), ("pausa", .8, 9, 9)), self.V, "Personalizado")
        self.assertEqual([x["texto"] for x in p], ["Já passou", " o ", "café"])
        self.assertEqual([x["pausa"] for x in p], [.8, 0, 0])
        self.assertEqual([x["a"]["db"] for x in p], [0, 0, 6])
        p = A.pedacos(self.fala(t, ("pronuncia", "cafééé", 12, 16)), self.V, "Personalizado")
        self.assertEqual("".join(x["texto"] for x in p), "Já passou o cafééé")

    def test_emocoes_misturam_por_peso_e_a_direcao_muda_aos_poucos(self):
        t = "Lá fora está frio, já passou o café"
        a = A.pedacos(self.fala(t, ("emocao", {"Mistério": 70, "Melancolia": 35}, 0, len(t))), self.V, "Propaganda")[0]["a"]
        self.assertLess(a["tom"], -.9)
        self.assertLess(a["vel"], .9)
        p = A.pedacos(self.fala(t, ("direcao", "Comece com energia e termine em voz baixa.", 0, len(t))), self.V, "Personalizado")
        db = [x["a"]["db"] for x in p]
        self.assertGreater(db[0], 0)
        self.assertLess(db[-1], -3)
        self.assertEqual(db, sorted(db, reverse=True))
        self.assertEqual(A.direcao("Comece com energia e termine em voz baixa.")[2], ["começa com energia", "termina voz baixa"])
        self.assertEqual(A.direcao("como um dia de sol")[2], [])

    def test_automatica_segue_o_perfil_e_depois_o_gosto(self):
        self.assertEqual(A.emocao_auto("Já passou o café?", "Propaganda"), "Curiosa")
        g = {"Propaganda": {"pergunta": {"Mistério": 2}}}
        self.assertEqual(A.emocao_auto("Já passou o café?", "Propaganda", gosto=g), "Mistério")

    def test_roteiro_de_texto(self):
        self.assertEqual(A.ler_roteiro("Lia: Oi.\n\nCaio: Olá: tudo bem?\nSó texto."), [("Lia", "Oi."), ("Caio", "Olá: tudo bem?"), ("", "Só texto.")])


class Tela(Base):
    def setUp(self):
        super().setUp()
        self.feitas = []

        def falar(_, partes, fonte, alvo, destino):
            texto = "".join(p["texto"] for p in partes)
            self.feitas.append((fonte, texto))
            t = np.arange(int(len(texto) * .09 * A.TAXA)) / A.TAXA
            sf.write(destino, .3 * np.sin(2 * np.pi * 200 * t), A.TAXA, subtype="PCM_24")
        p = mock.patch.object(A.Motor, "falar", falar)
        p.start()
        self.addCleanup(p.stop)

    def esperar(self, job):
        import fila
        for _ in range(400):
            j = fila.status(job)
            if j["estado"] in ("ok", "erro"):
                self.assertEqual(j["estado"], "ok", j.get("erro"))
                return j["resultado"]
            time.sleep(.02)
        self.fail("não terminou")

    def test_salva_reabre_apaga_e_recusa_o_que_nao_presta(self):
        i = self.post("audios/salvar", {"projeto": projeto(capa="", montagem={"x": 1})}).json["id"]
        self.assertEqual(self.post("audios/abrir", {"id": i}).json["projeto"]["montagem"], {"x": 1})
        self.assertEqual(self.c.get("/api/r53/audios").json["projetos"][0]["titulo"], "Café de inverno")
        ruim = projeto()
        ruim["falas"][0]["vozes"] = ["V9"]
        self.assertEqual(self.post("audios/salvar", {"projeto": ruim}).status_code, 422)
        self.assertEqual(self.post("audios/abrir", {"id": "../../x"}).status_code, 422)
        self.post("audios/apagar", {"id": i})
        self.assertEqual(self.c.get("/api/r53/audios").json["projetos"], [])

    def test_locucao_sai_no_tempo_do_roteiro_e_empurra_so_o_que_passou(self):
        p = projeto()
        p["falas"][2]["texto"] = "Café de inverno para a família inteira, todo dia."
        r = self.esperar(self.post("audios/gerar", {"projeto": p}).json["job"])
        self.assertEqual([x["voz"] for x in r["pistas"]], ["V1", "V2"])
        self.assertEqual(list(r["tempos"]["s2"]), [3.5, 6])                        # a sobreposição pedida continua
        self.assertEqual([a["id"] for a in r["avisos"]], ["s3"])
        self.assertAlmostEqual(r["tempos"]["s4"][0], 8 + r["avisos"][0]["sobra"], delta=.02)
        ativa = r["pistas"][1]["ativa"]
        self.assertAlmostEqual(ativa[0][0], 3500, delta=40)
        n = len(self.feitas)
        self.esperar(self.post("audios/gerar", {"projeto": p}).json["job"])
        self.assertEqual(len(self.feitas), n)                                # nada é falado duas vezes
        # a mistura é feita pelo motor do estúdio, com os arquivos que saíram daqui
        pr = {"titulo": "x", "pistas": [{"id": "v1", "nome": "Lia"}], "clips": [{"id": "c1", "pista": "v1", "nome": "Lia", "url": r["pistas"][0]["url"], "identidade": r["pistas"][0]["identidade"], "inicio_ms": 0, "recorte_ms": 0, "duracao_ms": 5000}]}
        self.assertEqual(self.post("estudio/mixar", {"projeto": pr}).status_code, 200)

    def test_gosto_so_conta_quando_a_tela_pede(self):
        for _ in range(2):
            g = self.post("audios/aprender", {"perfil": "Propaganda", "emocao": "Mistério", "texto": "Já passou?"}).json["gosto"]
        self.assertEqual(g["Propaganda"]["pergunta"]["Mistério"], 2)


if __name__ == "__main__":
    unittest.main()
