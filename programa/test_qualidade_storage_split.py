"""Testes de rotas reais da qualidade: armazenamento separado, PCM numérico não musical."""
import hashlib
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest
import wave
from flask import Flask
from mining_storage import generated, MARKER, CONFIG
from qualidade_sonora import registrar

def noise(path, seed):
    rng = random.Random(seed)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(b"".join(struct.pack("<h", rng.randrange(-1000, 1001)) for _ in range(1024)))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class QualityStorageSplit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "legacy"
        self.external = self.root.parent / "external"
        for r in (self.root, self.external):
            (r / "gerados").mkdir(parents=True)
            (r / "hybrid_separation_jobs").mkdir()
        (self.root / "dados_aprendizado").mkdir()
        self.config = self.root / "dados_aprendizado" / CONFIG
        self.config.write_text(json.dumps({"schema":1, "external_root":str(self.external)}))
        self.marker = self.external / MARKER
        self.marker.write_text(json.dumps({"schema":1,"data_root":str(self.root)}))
        self.old = self.root / "gerados" / "old.wav"
        self.new = self.external / "gerados" / "new.wav"
        noise(self.old, 1)
        noise(self.new, 2)
        self.cadas = []
        self.app = Flask(__name__)
        self.client = self.app.test_client()
        def no_ffmpeg():
            raise AssertionError("PCM nativo não requer decodificação externa")
        def resolver(url):
            rel = url.removeprefix("/gerados/")
            try:
                return str(generated(self.root,rel))
            except ValueError:
                return ""
        registrar(self.app, resolver, self.root / "gerados", no_ffmpeg,
                  lambda *args, **kwargs: self.cadas.append(args), data_root=self.root)
    def post(self, name):
        return self.client.post("/api/qualidade/espectro",json={"url":"/gerados/"+name})
    def test_numerical_analysis_both_volumes_same_contract(self):
        before = [sha(self.old),sha(self.new)]
        # Sem data_root (comportamento legado), a mesma origem externa era recusada,
        # embora o próprio resolvedor já a reconhecesse no PR #3.
        legacy=Flask("baseline")
        registrar(legacy,lambda url:str(self.new),self.old.parent,lambda:None,lambda *a:None)
        self.assertEqual(legacy.test_client().post("/api/qualidade/espectro",
                         json={"url":"/gerados/new.wav"}).status_code,422)
        for name in ("old.wav","new.wav"):
            r=self.post(name)
            self.assertEqual(r.status_code,200,r.json)
            self.assertEqual(r.json["frames"],1024)
            self.assertTrue(r.json["source_preserved"])
            self.assertTrue(r.json["complete_source"])
            self.assertFalse(r.json["audio_output"])
        self.assertEqual(before,[sha(self.old),sha(self.new)])
        self.assertEqual(self.cadas,[])
    def test_collision_and_invalid_marker_fail_closed(self):
        noise(self.external/"gerados"/"old.wav",3)
        self.assertEqual(self.post("old.wav").status_code,422)
        self.marker.write_text(json.dumps({"schema":1,"data_root":"other"}))
        self.assertEqual(self.post("new.wav").status_code,422)
    def test_traversal_and_missing_files(self):
        for name in ("../dados_aprendizado/mining_storage.json",
                     "not-there.wav", "a\\\\b.wav", ".hidden.wav"):
            self.assertEqual(self.post(name).status_code,422)
    def test_wrong_resolver_cannot_substitute_content(self):
        app=Flask("wrong")
        registrar(app,lambda url:str(self.old),self.root/"gerados",
                  lambda:None,lambda *a:None,data_root=self.root)
        r=app.test_client().post("/api/qualidade/espectro",json={"url":"/gerados/new.wav"})
        self.assertEqual(r.status_code,422)
    def test_legacy_no_config_and_nonstandard_legacy_registrar(self):
        self.config.unlink()
        self.assertEqual(self.post("old.wav").status_code,200)
        self.assertEqual(self.post("new.wav").status_code,422)
        app=Flask("legacy")
        registrar(app, lambda url:str(self.old), self.old.parent,lambda:None,lambda *a:None)
        self.assertEqual(app.test_client().post("/api/qualidade/espectro",json={"url":"/gerados/old.wav"}).status_code,200)

if __name__ == "__main__":
    unittest.main()
