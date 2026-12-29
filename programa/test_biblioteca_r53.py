# -*- coding: utf-8 -*-
"""Regra da biblioteca, lixeira, letra, formatos, artista e pasta de voz por idioma."""
import io
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from flask import Flask, jsonify

import biblioteca as BIB
import biblioteca_r53 as R53
import formatos_r53 as FMT
import vozes_r53 as VOZ


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def fala(segundos=9, sr=24000, f0=140):
    """Som harmônico com sílabas: basta para exercitar o corte e as medidas, não é voz humana."""
    t = np.arange(int(segundos * sr)) / sr
    x = sum(np.sin(2 * np.pi * f0 * k * t + 2 * np.sin(2 * np.pi * 4 * t)) / k for k in range(1, 12))
    return (0.25 * x * (0.55 + 0.45 * np.sin(2 * np.pi * 3 * t)) / np.abs(x).max()).astype("float32")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "gerados").mkdir()
        (self.raiz / "dados_aprendizado").mkdir()
        self.antes = (BIB.BIB, BIB.DADOS)
        BIB.BIB, BIB.DADOS = str(self.raiz / "dados_aprendizado" / "biblioteca_sons.json"), str(self.raiz / "dados_aprendizado")
        self.clones = {}
        self.app = Flask(__name__)
        from catalogo_r5 import register as catalogo
        self.app.add_url_rule("/api/biblioteca", "bib", lambda: jsonify(sons=BIB.listar()))
        catalogo(self.app, self.raiz)
        from lazy_import_r44 import register as fila
        fila(self.app, self.raiz, ffmpeg, guard=lambda: None)
        self.r = R53.register(self.app, self.raiz, ffmpeg)
        self.r.vozes.registrar_clone = lambda nome, refs: self.clones.__setitem__(nome, refs)
        self.c = self.app.test_client()

    def tearDown(self):
        BIB.BIB, BIB.DADOS = self.antes
        self.tmp.cleanup()

    def post(self, rota, corpo=None, **k):
        h = {"Origin": "http://localhost", "X-ORFEU-R53": self.r.csrf}
        return self.c.post("/api/r53/" + rota, headers=h, **({"json": corpo} if corpo is not None else k))

    def som(self, nome, tags, tipo="musica", **k):
        p = self.raiz / "gerados" / (nome + ".wav")
        sf.write(p, fala(2), 24000)
        BIB.add_som(nome, "/gerados/" + p.name, tags=tags, tipo=tipo, **k)
        return "/gerados/" + p.name

    def esperar_vozes(self):
        fim = time.time() + 60
        while time.time() < fim:
            e = [a["estado"] for v in self.r.vozes.listar() for ver in v["versoes"] for a in ver["arquivos"]]
            if all(x in ("pronto", "erro") for x in e):
                return e
            time.sleep(.1)
        self.fail("análise da voz não terminou")


class Regras(Base):
    def test_so_entra_o_que_o_orfeu_criou(self):
        self.som("criada", ["musica", "gerada"])
        self.som("anuncio", ["anuncio", "voz"], "locucao")
        self.som("importada", ["importado", "fonte_original"])
        self.som("pista", ["estimativa", "separacao-local", "r15"], "voz")
        d = self.c.get("/api/r53/biblioteca").get_json()
        self.assertEqual({(x["nome"], x["tipo"]) for x in d["trabalhos"]}, {("criada", "Música"), ("anuncio", "Propaganda")})
        self.assertEqual([x["nome"] for x in self.c.get("/api/r53/mineracao").get_json()["itens"]], ["importada"])

    def test_apagar_restaurar_e_apagar_de_vez(self):
        u = self.som("criada", ["musica"])
        self.assertEqual(self.post("apagar-de-vez", {"id": u}).status_code, 422)
        self.assertEqual(self.post("apagar", {"id": u}).status_code, 200)
        self.assertEqual(self.c.get("/api/r53/biblioteca").get_json()["trabalhos"], [])
        self.assertTrue((self.raiz / "gerados" / "criada.wav").exists())
        self.assertEqual(self.post("restaurar", {"id": u}).status_code, 200)
        self.post("apagar", {"id": u})
        (self.raiz / "dados_aprendizado" / "projeto.json").write_text('{"faixa":"/gerados/criada.wav"}')
        self.assertIn("projeto", self.post("apagar-de-vez", {"id": u}).get_json()["erro"])
        (self.raiz / "dados_aprendizado" / "projeto.json").unlink()
        self.assertEqual(self.post("apagar-de-vez", {"id": u}).status_code, 200)
        self.assertFalse((self.raiz / "gerados" / "criada.wav").exists())
        self.assertEqual(self.c.get("/api/r53/lixeira").get_json()["itens"], [])

    def test_sem_origem_ou_senha_da_tela_nada_muda(self):
        u = self.som("criada", ["musica"])
        self.assertEqual(self.c.post("/api/r53/apagar", json={"id": u}).status_code, 403)
        self.assertEqual(len(BIB.listar()), 1)

    def test_onda_e_real_e_nao_sai_da_pasta(self):
        u = self.som("criada", ["musica"])
        d = self.c.get("/api/r53/onda", query_string={"url": u, "n": 48}).get_json()
        self.assertEqual(len(d["picos"]), 48)
        self.assertAlmostEqual(d["duracao"], 2, delta=.1)
        self.assertEqual(self.c.get("/api/r53/onda", query_string={"url": "/gerados/../dados_aprendizado/x.json"}).status_code, 422)


class Letra(Base):
    def test_letra_da_criacao_vai_e_volta_em_txt(self):
        u = self.som("Maré alta", ["musica"], source_metadata={"letra": "[Verso]\nO mar"})
        self.assertEqual(self.c.get("/api/r53/letra", query_string={"url": u}).get_json()["letra"], "[Verso]\nO mar")
        self.assertEqual(self.post("letra", {"url": u, "letra": "Novo\nção"}).status_code, 200)
        r = self.c.get("/api/r53/letra.txt", query_string={"url": u})
        self.assertEqual(r.data.decode("utf-8-sig"), "Novo\r\nção\r\n")
        volta = self.post("letra/ler-arquivo", data={"arquivo": (io.BytesIO(r.data), "letra.txt")}, content_type="multipart/form-data")
        self.assertEqual(volta.get_json()["letra"], "Novo\nção")

    def test_formatos_de_letra(self):
        self.assertEqual(FMT.texto_da_letra("a.lrc", "[ar:X]\n[00:12.00]Oi\n[00:15.10]Olá".encode()), "Oi\nOlá")
        self.assertEqual(FMT.texto_da_letra("a.srt", b"1\n00:00:01,000 --> 00:00:02,000\nOi\n\n2\n00:00:03,000 --> 00:00:04,000\nTchau"), "Oi\nTchau")
        self.assertEqual(FMT.texto_da_letra("a.txt", "canção".encode("cp1252")), "canção")
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Um</w:t></w:r></w:p><w:p><w:r><w:t>Dois</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(FMT.texto_da_letra("a.docx", b.getvalue()), "Um\nDois")
        with self.assertRaises(ValueError):
            FMT.texto_da_letra("a.mp3", b"x")


class Entrada(Base):
    def arquivo(self, nome, *extra):
        w = self.raiz / "x.wav"
        sf.write(w, fala(2), 24000)
        p = self.raiz / nome
        subprocess.run([ffmpeg(), "-loglevel", "error", "-y", "-i", str(w), *extra, str(p)], check=True)
        return p

    def enviar(self, p):
        return self.post("entrada", data={"arquivo": (io.BytesIO(p.read_bytes()), p.name)}, content_type="multipart/form-data")

    def test_formatos_comuns_e_raros_de_audio_e_video(self):
        for nome in ("a.mp3", "b.caf", "c.au", "d.mka", "e.3gp", "f.ts", "g.wv", "h.ac3", "i.flv"):
            with self.subTest(nome):
                extra = ["-ar", "44100"] if nome in ("i.flv",) else ["-c:a", "aac"] if nome in ("e.3gp",) else []
                r = self.enviar(self.arquivo(nome, *extra))
                self.assertEqual((r.status_code, r.get_json().get("adicionados")), (200, 1), r.get_json())
        itens = self.c.get("/api/r53/entrada").get_json()["itens"]
        self.assertEqual(len(itens), 9)
        self.assertEqual(self.c.get(itens[0]["url"]).status_code, 200)
        self.assertEqual(self.post("entrada/retirar", {"id": itens[0]["id"]}).status_code, 200)
        self.assertEqual(len(self.c.get("/api/r53/entrada").get_json()["itens"]), 8)

    def test_documento_e_arquivo_sem_som_sao_recusados(self):
        p = self.raiz / "x.pdf"
        p.write_bytes(b"%PDF-1.4")
        self.assertIn("letra", self.enviar(p).get_json()["erro"])
        p = self.raiz / "x.zip"
        p.write_bytes(b"PK00")
        self.assertIn("som", self.enviar(p).get_json()["erro"])

    def test_clonar_exige_autorizacao_e_dono_da_voz(self):
        self.enviar(self.arquivo("a.mp3"))
        self.assertIn("autoriza", self.post("entrada/iniciar", {"clonar": True, "artista": "X"}).get_json()["erro"])
        self.assertIn("quem", self.post("entrada/iniciar", {"clonar": True, "autorizado": True}).get_json()["erro"])

    def test_mesmo_artista_depois_de_importar(self):
        u = [self.som(n, ["importado", "fonte_original"]) for n in ("um", "dois")]
        self.assertEqual(self.post("artista", {"urls": u, "artista": "Banda X"}).get_json()["marcadas"], 2)
        d = self.c.get("/api/r53/mineracao").get_json()
        self.assertEqual({x["artista"] for x in d["itens"]}, {"Banda X"})
        self.assertEqual(d["artistas"], ["Banda X"])
        self.assertEqual(self.post("artista", {"urls": ["/gerados/nada.wav"], "artista": "X"}).status_code, 422)

    def test_voz_separada_vai_para_a_pasta_do_artista(self):
        self.enviar(self.arquivo("a.mp3"))
        ident = self.r.escolhidos()[0]["id"]
        q = self.r._fila()
        q.start = lambda: None
        self.r._vigiar = lambda: None
        self.assertEqual(self.post("entrada/iniciar", {"clonar": True, "autorizado": True, "artista": "Banda X", "idioma": "en"}).status_code, 200)
        self.assertEqual(self.r.colher_uma_vez(), 1)
        sf.write(self.raiz / "gerados" / "v.wav", fala(12), 24000)
        self.app.extensions["r15_pipeline"] = type("P", (), {"adapter": None, "status": lambda s: {"jobs": {"s" * 64: {"state": "awaiting_validation", "products": [{"label": "vocals", "url": "/gerados/v.wav"}]}}}})()
        q.update(ident, state="complete", sha="s" * 64)
        self.assertEqual(self.r.colher_uma_vez(), 0)
        self.assertEqual(self.esperar_vozes(), ["pronto"])
        self.assertEqual(list(self.clones), ["Banda X (inglês)"])


class PastaDeVoz(Base):
    def importar(self, i, idioma, f0, nome="a.wav", s=14, **k):
        b = io.BytesIO()
        sf.write(b, fala(s, f0=f0), 24000, format="WAV")
        b.seek(0)
        return self.post("vozes/importar", data={"arquivo": (b, nome), "id": i, "idioma": idioma, "autorizado": "true", **k}, content_type="multipart/form-data")

    def test_revisao_liga_voz_extraida_a_uma_voz_e_idioma(self):
        i = self.post("vozes", {"nome": "Z", "idioma": "pt", "autorizado": True}).get_json()["id"]
        url = self.som("pista voz", ["r15"], "voz")
        corpo = {"id": i, "idioma": "en", "url": url, "nome": "musica.mp3"}
        self.assertIn("autoriza", self.post("vozes/vincular", corpo).get_json()["erro"])
        self.assertEqual(self.post("vozes/vincular", corpo | {"url": "/gerados/../x", "autorizado": True}).status_code, 422)
        self.assertEqual(self.post("vozes/vincular", corpo | {"autorizado": True}).status_code, 200)
        self.esperar_vozes()
        v = self.r.vozes.listar()[0]["versoes"]
        self.assertEqual([len(x["arquivos"]) for x in v], [0, 1])
        self.assertTrue(v[1]["arquivos"][0]["separado"])
        from vozes_r53 import sha_arquivo
        self.assertEqual(self.r.vozes.dono_do_audio(sha_arquivo(self.r.arquivo(url))), i)

    def test_versoes_por_idioma_sao_separadas(self):
        self.assertIn("autoriza", self.post("vozes", {"nome": "X"}).get_json()["erro"])
        i = self.post("vozes", {"nome": "X", "tipo": "Canto", "timbre": "Suave", "idioma": "pt", "autorizado": True}).get_json()["id"]
        self.assertIn("Já existe", self.post("vozes", {"nome": "x", "autorizado": True}).get_json()["erro"])
        self.post("vozes/versao", {"id": i, "idioma": "en"})
        self.assertEqual(self.importar(i, "pt", 120).status_code, 200)
        self.assertEqual(self.importar(i, "en", 260, "b.wav").status_code, 200)
        self.assertTrue(self.importar(i, "pt", 120).get_json()["repetido"])
        self.assertEqual(self.esperar_vozes(), ["pronto", "pronto"])
        v = self.c.get("/api/r53/vozes").get_json()["vozes"][0]
        self.assertEqual([x["nome"] for x in v["versoes"]], ["português", "inglês"])
        self.assertFalse(v["versoes"][0]["arquivos"][0]["separado"])   # sem separador aqui: a tela precisa avisar
        self.assertEqual(set(self.clones), {"X (português)", "X (inglês)"})
        self.assertTrue(all(Path(p).is_file() for p in self.clones["X (inglês)"]))
        self.assertFalse(set(self.clones["X (inglês)"]) & set(self.clones["X (português)"]))
        self.assertEqual(self.c.get(v["versoes"][0]["amostras"][0]).status_code, 200)
        cat = self.c.get("/api/r53/biblioteca").get_json()
        self.assertEqual([(x["nome"], x["etiquetas"]) for x in cat["vozes"]], [("X", ["Canto", "Suave"])])
        self.assertEqual(self.c.get("/api/r53/mineracao").get_json()["itens"], [])   # o arquivo é só daquela voz
        # apagar um arquivo desfaz a versão; apagar a voz passa pela lixeira
        self.post("vozes/apagar-arquivo", {"id": i, "idioma": "en", "arquivo": v["versoes"][1]["arquivos"][0]["id"]})
        self.assertEqual(self.clones["X (inglês)"], [])
        self.post("apagar", {"id": i})
        self.assertEqual(self.c.get("/api/r53/biblioteca").get_json()["vozes"], [])
        self.post("restaurar", {"id": i})
        self.post("apagar", {"id": i})
        self.assertEqual(self.post("apagar-de-vez", {"id": i}).status_code, 200)
        self.assertFalse((self.r.vozes.pasta / i).exists())

    def test_instrumentos_sao_retirados_quando_ha_separador(self):
        visto = []

        def separador(fonte, trabalho):
            visto.append(Path(fonte).suffix)
            sf.write(Path(trabalho) / "so-voz.wav", fala(10), 24000)
            return Path(trabalho) / "so-voz.wav"
        self.r.vozes.separador = separador
        i = self.r.vozes.criar("Y", idioma="pt", autorizado=True)
        self.importar(i, "pt", 100)
        self.esperar_vozes()
        self.assertEqual(visto, [".wav"])
        self.assertTrue(self.r.vozes.listar()[0]["versoes"][0]["arquivos"][0]["separado"])

    def test_silencio_da_erro_claro(self):
        i = self.r.vozes.criar("Z", idioma="pt", autorizado=True)
        p = self.raiz / "s.wav"
        sf.write(p, np.zeros(24000 * 5), 24000)
        self.r.vozes.importar(i, "pt", p, "s.wav")
        self.assertEqual(self.esperar_vozes(), ["erro"])
        self.assertIn("claro", self.r.vozes.listar()[0]["versoes"][0]["arquivos"][0]["erro"])


if __name__ == "__main__":
    unittest.main()
