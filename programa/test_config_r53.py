"""Configurações: preferências conferidas, cópias dos projetos e recuperação sem tocar no atual."""
import json, time, unittest
from test_biblioteca_r53 import Base
import config_r53 as C


class Preferencias(Base):
    def cfg(self):
        return self.app.extensions["biblioteca_r53"].config

    def test_guarda_e_recusa_valor_fora_da_lista(self):
        self.assertEqual(self.post("config", {"geral": {"escala": 110}}).status_code, 200)
        self.assertEqual(self.c.get("/api/r53/config").json["cfg"]["geral"]["escala"], 110)
        self.assertEqual(json.loads(self.cfg().arq.read_text("utf-8"))["geral"]["escala"], 110)
        for ruim in ({"geral": {"escala": 300}}, {"x": {}}, {"audio": {"ganho": 99}}, {"audio": {"ganho": True}}, {"atalhos": {"tocar": "ctrl+ctrl+ctrl+ctrl+a"}}):
            self.assertEqual(self.post("config", ruim).status_code, 422, ruim)
        self.assertEqual(self.c.get("/api/r53/config").json["cfg"]["geral"]["escala"], 110)

    def test_versao_igual_a_do_instalador(self):
        import pathlib
        self.assertEqual(json.loads((pathlib.Path(C.__file__).parent.parent / "instalador.json").read_text("utf-8"))["versao"], C.VERSAO)

    def test_copia_so_o_que_mudou_e_recupera_como_projeto_novo(self):
        b = self.app.extensions["biblioteca_r53"]
        r = b.musica.salvar({"titulo": "Minha canção", "letra": "um"})
        self.assertEqual((self.cfg().copiar(), self.cfg().copiar()), (1, 0))
        time.sleep(1.1)
        b.musica.salvar({"id": r["id"], "titulo": "Minha canção", "letra": "dois"})
        self.assertEqual(self.cfg().copiar(), 1)
        cs = self.cfg().copias("musica", r["id"])["copias"]
        self.assertEqual(len(cs), 2)
        self.assertTrue(all(c["inteira"] for c in cs))
        n = self.cfg().recuperar({"tipo": "musica", "id": r["id"], "arquivo": cs[-1]["arquivo"], "nome": "Volta"})
        self.assertNotEqual(n["id"], r["id"])
        t = {i: p for _, i, p, _ in self.cfg().projetos()}
        self.assertEqual((t[r["id"]]["letra"], t[n["id"]]["letra"]), ("dois", "um"))

    def test_copia_danificada_nao_volta(self):
        b = self.app.extensions["biblioteca_r53"]
        r = b.musica.salvar({"titulo": "A", "letra": "um"})
        self.cfg().copiar()
        q = self.cfg()._arquivos(self.cfg()._onde("musica", r["id"]))[0]
        q.write_text(q.read_text("utf-8").replace('"um"', '"xx"'), "utf-8")
        with self.assertRaises(ValueError):
            self.cfg().recuperar({"tipo": "musica", "id": r["id"], "arquivo": q.stem, "nome": "B"})


if __name__ == "__main__":
    unittest.main()
