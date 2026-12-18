import concurrent.futures
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import projetos as P
import backup_local as B

class TestProjetosSQLite(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.data=self.root/"dados_aprendizado";self.data.mkdir()
        self.legacy=self.data/"projetos.json"
        self.patch=patch.object(P,"PROJ",str(self.legacy));self.patch.start();self.addCleanup(self.patch.stop)

    def seed(self,doc):
        self.legacy.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
        return self.legacy.read_bytes()

    def old(self):
        return {"extra_raiz":{"origem":"antiga"},"projetos":[
            {"id":93,"nome":"Primeiro ☀","criado":"01/12/2026","itens":["/gerados/a.wav","/gerados/b.wav","/gerados/a.wav"],"meta":{"tag":"x"}},
            {"id":0,"nome":"Segundo","criado":"02/12/2026","itens":[]}]}

    def test_migration_roundtrip_preserves_legacy_and_extras(self):
        d=self.old();raw=self.seed(d)
        self.assertEqual(P.exportar(),d)
        self.assertEqual(P.estado()["sha256_legado"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(P.estado()["migrados"],2)
        self.assertEqual(P.estado()["integridade"],"ok")
        self.assertEqual([p["id"] for p in P.listar()],[93,0])
        self.assertEqual(P.obter(93)["meta"],{"tag":"x"})
        self.assertEqual(P.criar("Novo")["id"],94)
        self.assertEqual(P.listar()[0]["nome"],"Novo")
        P.renomear(0,"Zero válido")
        self.assertEqual(P.obter(0)["nome"],"Zero válido")
        self.assertEqual(self.legacy.read_bytes(),raw)
        self.assertEqual(P.exportar()["extra_raiz"],d["extra_raiz"])

    def test_crud_persists_no_duplicate_or_media_delete(self):
        audio=self.root/"gerados"/"a.wav";audio.parent.mkdir();audio.write_bytes(b"pcm")
        p=P.criar("a");pid=p["id"]
        P.add_item(pid,"/gerados/a.wav");P.add_item(pid,"/gerados/a.wav")
        self.assertEqual(P.obter(pid)["itens"],["/gerados/a.wav"])
        self.assertEqual(P.listar()[0]["n"],1)
        self.assertEqual(P.renomear(pid,"B")["nome"],"B")
        self.assertEqual(P.remove_item(pid,"/gerados/a.wav")["itens"],[])
        self.assertTrue(P.apagar(pid))
        self.assertFalse(P.apagar(pid))
        self.assertEqual(audio.read_bytes(),b"pcm")
        self.assertGreater(P.criar("C")["id"],pid)

    def test_duplicate_or_corrupt_legacy_refused(self):
        d=self.old();d["projetos"][1]["id"]=d["projetos"][0]["id"];raw=self.seed(d)
        with self.assertRaises(ValueError):P.listar()
        self.assertEqual(self.legacy.read_bytes(),raw)
        self.legacy.write_text("{")
        with self.assertRaises(ValueError):P.listar()
        self.assertEqual(self.legacy.read_text(),"{")
        self.seed(self.old());self.assertEqual(len(P.listar()),2)

    def test_corrupt_db_never_recreated_from_stale_json(self):
        self.seed(self.old());P.listar()
        db=P._db_path();db.write_bytes(b"bad sqlite")
        with self.assertRaises(sqlite3.DatabaseError):P.listar()
        self.assertEqual(db.read_bytes(),b"bad sqlite")

    def test_failure_before_commit(self):
        p=P.criar("original");pid=p["id"]
        with patch.object(P,"_commit",side_effect=OSError("disco cheio")):
            with self.assertRaises(OSError):P.renomear(pid,"novo")
        self.assertEqual(P.obter(pid)["nome"],"original")

    def test_concurrent_creates_and_updates(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            projects=list(ex.map(lambda i:P.criar("Projeto "+str(i)),range(48)))
        ids={p["id"] for p in projects};self.assertEqual(len(ids),48)
        pid=projects[0]["id"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(lambda i:P.add_item(pid,"/gerados/"+str(i)+".wav"),range(40)))
        self.assertEqual(len(P.obter(pid)["itens"]),40)
        self.assertEqual(len(P.listar()),48)

    def test_process_death_rolls_back(self):
        p=P.criar("preservado")
        code="import projetos as p,os,sys;p.PROJ=sys.argv[1];p._commit=lambda conn:os._exit(8);p.renomear(int(sys.argv[2]),'perdido')"
        r=subprocess.run([sys.executable,"-c",code,str(self.legacy),str(p["id"])],cwd=Path(__file__).parent)
        self.assertEqual(r.returncode,8)
        self.assertEqual(P.obter(p["id"])["nome"],"preservado")
        self.assertEqual(P.estado()["integridade"],"ok")

    def test_export_and_rollback_compatibility(self):
        raw=self.seed(self.old());p=P.criar("Novo")
        dest=self.root/"exportado.json";P.exportar_arquivo(dest)
        self.assertEqual(json.loads(dest.read_text(encoding="utf-8")),P.exportar())
        self.assertEqual(self.legacy.read_bytes(),raw)
        for file in (dest,self.legacy,P._db_path()):
            with self.assertRaises(FileExistsError):P.exportar_arquivo(file)

    def test_backup_restore_sqlite_and_legacy(self):
        raw=self.seed(self.old());P.criar("Atual")
        expected=P.exportar();r=B.criar(self.root)
        z=self.root/"gerados"/Path(r["url"]).name
        d=B.verificar(z)
        self.assertIn("dados_aprendizado/projetos.sqlite3",d["arquivos"])
        dest=self.root/"restaurado";B.recuperar(z,dest)
        old=dest/"dados_aprendizado"/"projetos.json"
        self.assertEqual(old.read_bytes(),raw)
        with patch.object(P,"PROJ",str(old)):
            self.assertEqual(P.exportar(),expected)
            self.assertEqual(P.estado()["integridade"],"ok")

    def test_repair_keeps_corrupt_legacy(self):
        import reparo
        self.legacy.write_text("{")
        with patch.multiple(reparo,DADOS=str(self.data),APP_DIR=str(self.root),PASTAS={}):
            reparo.reparar()
            self.assertEqual(self.legacy.read_text(),"{")

    def test_backend_real_api(self):
        from backend import app
        import biblioteca
        with patch.object(biblioteca,"listar",return_value=[{"url":"/gerados/a.wav","nome":"A","tipo":"som"}]):
            c=app.test_client()
            p=c.post("/api/projeto_criar",json={"nome":"API"}).json;pid=p["id"]
            self.assertEqual(c.get("/api/projetos/estado").json["motor"],"SQLite")
            self.assertTrue(c.post("/api/projeto_add",json={"id":pid,"url":"/gerados/a.wav"}).json["ok"])
            self.assertEqual(c.get("/api/projeto?id="+str(pid)).json["itens"][0]["nome"],"A")
            self.assertEqual(c.post("/api/projeto_renomear",json={"id":pid,"nome":"Editado"}).json["nome"],"Editado")
            r=c.get("/api/projetos/exportar");self.assertEqual(r.status_code,200)
            self.assertEqual(r.json["projetos"][0]["nome"],"Editado")
            self.assertEqual(c.post("/api/projeto_renomear",json={"id":pid,"nome":""}).status_code,422)
            self.assertTrue(c.post("/api/projeto_remove",json={"id":pid,"url":"/gerados/a.wav"}).json["ok"])
            self.assertTrue(c.post("/api/projeto_apagar",json={"id":pid}).json["ok"])
            self.assertEqual(c.get("/api/projeto?id="+str(pid)).status_code,404)

if __name__=="__main__":unittest.main()
