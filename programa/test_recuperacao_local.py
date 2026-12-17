import tempfile
import unittest
import hashlib
import json
from pathlib import Path
from backup_local import criar
from recuperacao_local import recuperar_local

class TestRecuperacao(unittest.TestCase):
    def test_roundtrip_migracao(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"dados_aprendizado").mkdir();(root/"gerados"/".arranjos").mkdir(parents=True)
            files={"dados_aprendizado/config.json":b'{"qualidade":"baixa","custom":42}',"gerados/audio.wav":b"PCM fixture",
                   "gerados/.arranjos/a.json":b'{"projeto":{"pistas":[{}],"clips":[{}]},"historico":[]}'}
            for rel,data in files.items():(root/rel).write_bytes(data)
            r=criar(root);rep=recuperar_local(root,Path(r["url"]).name)
            self.assertTrue(rep["sha256_confere"]);self.assertEqual(rep["arquivos_verificados"],3)
            for rel,data in files.items():
                self.assertEqual(hashlib.sha256((Path(rep["restaurado"])/rel).read_bytes()).digest(),hashlib.sha256(data).digest())
                self.assertEqual((root/rel).read_bytes(),data)
            cfg=json.loads((Path(rep["migrado"])/"dados_aprendizado/config.json").read_text())
            self.assertEqual(cfg["custom"],42);self.assertEqual(cfg["qualidade"],"baixa");self.assertIn("voz_padrao",cfg)
            p=json.loads((Path(rep["migrado"])/"gerados/.arranjos/a.json").read_text())["projeto"]
            self.assertEqual(p["pistas"][0]["fx"],[]);self.assertEqual(p["clips"][0]["warp"],[])
            self.assertEqual(len(rep["alterados_migracao"]),2)
            with self.assertRaises(ValueError):recuperar_local(root,"../bad.zip")
if __name__=="__main__":unittest.main()
