import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from backup_historico import extract
from recuperacao_local import importar_zip

class TestHistorico(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.zip=self.root/"antigo.zip"
    def make(self,items):
        with zipfile.ZipFile(self.zip,"w") as z:
            for n,b in items:z.writestr(n,b)
    def test_hash_and_opt_in(self):
        self.make([("programa/gerados/audio.wav",b"pcm"),("programa/dados_aprendizado/config.json",b"{}")])
        with self.zip.open("rb") as f:
            with self.assertRaises(ValueError):importar_zip(self.root,f)
        original=self.zip.read_bytes()
        with patch("recuperacao_local.migrar",return_value=[]):
            with self.zip.open("rb") as f:r=importar_zip(self.root,f,True)
        self.assertFalse(r["sha256_confere"]);self.assertTrue(r["historico_sem_manifesto"])
        self.assertEqual(r["arquivos_verificados"],0);self.assertEqual(r["arquivos_extraidos"],2)
        self.assertEqual((Path(r["restaurado"])/"gerados/audio.wav").read_bytes(),b"pcm")
        self.assertEqual(self.zip.read_bytes(),original)
        self.assertFalse((self.root/"gerados").exists())
    def test_reject_unsafe(self):
        for name in ("gerados/../escape", "gerados/CON.wav", "gerados/a:stream", "/gerados/x", "programa/backend.py"):
            self.make([(name,b"x")])
            with self.assertRaises(ValueError):extract(self.zip,self.root/"out")
            self.assertFalse((self.root/"out").exists())
    def test_duplicate_and_file_dir(self):
        for items in ([("gerados/A.wav",b"x"),("gerados/a.wav",b"y")],[("gerados/a",b"x"),("gerados/a/b",b"y")]):
            self.make(items)
            with self.assertRaises(ValueError):extract(self.zip,self.root/"out")
    def test_reject_link_and_limit(self):
        i=zipfile.ZipInfo("gerados/link");i.create_system=3;i.external_attr=0o120777<<16
        self.make([(i,b"../../outside")])
        with self.assertRaises(ValueError):extract(self.zip,self.root/"out")
        self.make([("gerados/a.wav",b"xyz")])
        with patch("backup_historico.MAX_BYTES",2):
            with self.assertRaises(ValueError):extract(self.zip,self.root/"out")
    def test_manifest_and_inventory(self):
        self.make([("gerados/audio.wav",b"audio")])
        d=extract(self.zip,self.root/"out")
        self.assertEqual(d["arquivos"]["gerados/audio.wav"]["sha256_atual"],hashlib.sha256(b"audio").hexdigest())
        self.assertFalse(d["proveniencia_historica_verificada"])
        self.make([("manifesto_backup.json",b"{}"),("gerados/audio.wav",b"audio")])
        with self.assertRaises(ValueError):extract(self.zip,self.root/"out2")
