import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import data_root as D

class TestDataRoot(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name).resolve();self.app=self.base/"app";self.app.mkdir()
        self.external=self.base/"dados"
    def put(self,relative,content):
        p=self.app/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
        return p
    def test_canonical_path_alias(self):
        alias=self.base/"alias"
        try:
            alias.symlink_to(self.app,target_is_directory=True)
        except OSError:
            self.skipTest("Ambiente sem permissão para criar alias de diretório.")
        with patch.dict(os.environ,{"ORFEU_DATA_DIR":""}):
            self.assertEqual(D.root_for(alias),self.app)
        # Also verifies that aliases cannot bypass the no-nesting restriction.
        with self.assertRaises(ValueError):
            D.new_root(alias/"dados",self.app)
    def test_legacy_default_and_initialized_opt_in(self):
        with patch.dict(os.environ,{"ORFEU_DATA_DIR":""}):
            self.assertEqual(D.root_for(self.app),self.app)
        with patch.dict(os.environ,{"ORFEU_DATA_DIR":str(self.external)}):
            with self.assertRaises(ValueError):D.root_for(self.app)
            D.new_root(self.external,self.app)
            self.assertEqual(D.root_for(self.app),self.external)
            self.assertEqual(Path(D.data_path(self.app,"gerados","a.wav")),self.external/"gerados/a.wav")
            with self.assertRaises(FileExistsError):D.new_root(self.external,self.app)
    def test_migrate_hash_and_identity(self):
        files={"dados_aprendizado/config.json":b'{"tema":"x"}',"gerados/a.wav":b"pcm",
               "gerados/.arranjos/p.json":b"{}", "gostos.json":b'{"x":1}',"uploads/ref.wav":b"ref"}
        for k,v in files.items():self.put(k,v)
        old_backup=self.put("gerados/backup_orfeu_abc.zip",b"old")
        code=self.put("backend.py",b"source")
        rep=D.migrate(self.app,self.external,self.app)
        self.assertEqual(rep["arquivos"],len(files));self.assertTrue(rep["sha256_verificado"])
        for k,v in files.items():
            dst=self.external/("dados_aprendizado/gostos.json" if k=="gostos.json" else k)
            self.assertEqual(dst.read_bytes(),v)
            self.assertEqual(dst.stat().st_mtime_ns,(self.app/k).stat().st_mtime_ns)
            self.assertEqual((self.app/k).read_bytes(),v)
        self.assertFalse((self.external/"backend.py").exists());self.assertEqual(code.read_bytes(),b"source")
        self.assertFalse((self.external/"gerados"/old_backup.name).exists());self.assertEqual(old_backup.read_bytes(),b"old")
        with self.assertRaises(FileExistsError):D.migrate(self.app,self.external,self.app)
    def test_reject_inside_or_parent_and_relative(self):
        for path in (self.app,self.app/"dados",self.base,Path("relative")):
            with self.assertRaises(ValueError):D.new_root(path,self.app)
    def test_conflict_preserves_legacy(self):
        self.put("gostos.json",b"one");self.put("dados_aprendizado/gostos.json",b"two")
        with self.assertRaises(ValueError):D.migrate(self.app,self.external,self.app)
        self.assertFalse(self.external.exists())
        self.assertEqual((self.app/"gostos.json").read_bytes(),b"one")

    def test_actual_backend_separate_root(self):
        D.new_root(self.external,self.app)
        code=r"""
from pathlib import Path
import json, os
import backend,projetos,biblioteca,config
root=Path(os.environ['ORFEU_DATA_DIR']).resolve();c=backend.app.test_client()
assert Path(backend.DATA_ROOT)==root and Path(projetos.PROJ).parent==root/'dados_aprendizado'
assert Path(biblioteca.BIB).parent==root/'dados_aprendizado'
assert c.post('/api/config',json={'qualidade':'alta'}).status_code==200
p=c.post('/api/projeto_criar',json={'nome':'Externo'}).json
d={'projeto':{'tempo':500000,'notas':[{'nota':69,'inicio':0,'duracao':480}]},'biblioteca':True,'onda':'seno'}
r=c.post('/api/midi_studio/sintetizar',json=d)
assert r.status_code==200,r.json
u=r.json['url'];assert u.startswith('/gerados/')
assert c.get(u).status_code==200
assert c.post('/api/projeto_add',json={'id':p['id'],'url':u}).json['ok']
assert backend._resolver_local(u)==str(root/u.lstrip('/'))
assert c.get('/api/projetos/estado').json['integridade']=='ok'
s=c.post('/api/sessao/midi',json={'revisao':0,'dados':{'projeto':d['projeto'],'patches':{},'onda':'seno','avancado':False}})
assert s.status_code==200,s.json
assert c.post('/api/backup').status_code==200
print(json.dumps({'id':p['id'],'url':u}))
"""
        env={**os.environ,"ORFEU_DATA_DIR":str(self.external)}
        r=subprocess.run([sys.executable,"-c",code],cwd=Path(__file__).parent,env=env,capture_output=True,text=True,timeout=90)
        self.assertEqual(r.returncode,0,r.stderr+"\n"+r.stdout)
        for name in ("config.json","projetos.sqlite3","biblioteca_sons.json","sessao_midi.json"):
            self.assertTrue((self.external/"dados_aprendizado"/name).is_file(),name)
        self.assertTrue(list((self.external/"gerados").glob("*.wav")))
        self.assertTrue(list((self.external/"gerados").glob("backup_orfeu_*.zip")))

if __name__=="__main__":unittest.main()
