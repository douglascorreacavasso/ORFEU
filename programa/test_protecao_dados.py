import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import backup_local as B

class TestProtecao(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for rel,body in (("gerados/audio.wav",b"audio"),("gerados/.arranjos/p.json",b'{"clips":[]}'),("uploads/ref.wav",b"ref"),
                         ("vozes_clonadas/voz.wav",b"voice"),("dados_aprendizado/smr_projeto.json",b"{}")):
            p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
    def test_backup_recuperacao(self):
        r=B.criar(self.root);z=self.root/"gerados"/Path(r["url"]).name
        self.assertEqual(r["arquivos"],5)
        d=B.verificar(z);self.assertIn("gerados/.arranjos/p.json",d["arquivos"])
        dest=self.root/"recuperado";B.recuperar(z,dest)
        for rel,item in d["arquivos"].items():
            self.assertEqual((dest/rel).read_bytes(),(self.root/rel).read_bytes())
            self.assertEqual((dest/rel).stat().st_mtime_ns,item["mtime_ns"])
        with self.assertRaises(FileExistsError):B.recuperar(z,dest)
        self.assertEqual(B.criar(self.root)["arquivos"],5)
    def test_recusa_travessia_e_hash(self):
        z=self.root/"bad.zip"
        for name in ("gerados/../evil.wav","gerados/audio.wav"):
            with zipfile.ZipFile(z,"w") as f:
                f.writestr(name,b"audio")
                f.writestr(B.MANIFEST,json.dumps({"schema":1,"arquivos":{name:{"bytes":5,"mtime_ns":0,"sha256":"0"*64}}}))
            with self.assertRaises(ValueError):B.recuperar(z,self.root/"bad_restore")
            self.assertFalse((self.root/"bad_restore").exists())
        self.assertFalse((self.root/"evil.wav").exists())
    def test_lixeira_cache_e_corrupcao(self):
        import biblioteca as bib
        import cache
        data=self.root/"dados_aprendizado";idx=data/"cache.json";db=data/"bib.json"
        with patch.multiple(bib,DADOS=str(data),BIB=str(db),APP_DIR=str(self.root)),patch.multiple(cache,IDX=str(idx),APP_DIR=str(self.root)):
            u="/gerados/audio.wav";bib.add_som("audio",u);cache.guardar("k",u)
            self.assertEqual(cache.limpar_contagem(),1)
            self.assertTrue((self.root/"gerados/audio.wav").exists())
            self.assertTrue(bib.apagar(u));self.assertEqual(bib.listar(),[])
            self.assertEqual(len(bib.lixeira()),1);self.assertTrue(bib.restaurar(u))
            self.assertFalse(bib.apagar("/gerados/inexistente.wav"))
            self.assertEqual((self.root/"gerados/audio.wav").read_bytes(),b"audio")
            db.write_text("{",encoding="utf-8")
            with self.assertRaises(ValueError):bib.add_som("x",u)
            self.assertEqual(db.read_text(),"{")
    def test_config_projetos_atomicos(self):
        import config,projetos
        data=self.root/"dados_aprendizado"
        with patch.object(config,"CFG",str(data/"config.json")),patch.object(projetos,"PROJ",str(data/"projetos.json")):
            config.salvar({"qualidade":"alta"});p=projetos.criar("teste")
            projetos.add_item(p["id"],"/gerados/audio.wav")
            self.assertEqual(projetos.obter(p["id"])["itens"],["/gerados/audio.wav"])
            with patch.object(config,"salvar_json",side_effect=OSError("falha")):
                with self.assertRaises(OSError):config.salvar({"qualidade":"baixa"})
            # Projetos agora usa uma transação SQLite: simular falha no commit,
            # não no gravador de JSON que a versão anterior utilizava.
            with patch.object(projetos,"_commit",side_effect=OSError("falha")):
                with self.assertRaises(OSError):projetos.apagar(p["id"])
            self.assertEqual(config.obter()["qualidade"],"alta")
            self.assertIsNotNone(projetos.obter(p["id"]))

if __name__=="__main__":unittest.main()
