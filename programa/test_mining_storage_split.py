import json, tempfile, unittest, types, hashlib
from pathlib import Path
from unittest.mock import patch
import mining_storage as S

class SplitStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=Path(self.temp.name).resolve()
        self.root=self.base/"legacy";self.root.mkdir()
        (self.root/"orfeu_dados.json").write_text('{"schema":1}')
        (self.root/"dados_aprendizado").mkdir()
        (self.root/"gerados").mkdir();(self.root/"hybrid_separation_jobs").mkdir()
        self.dest=self.base/"external"
        self.old=self.root/"gerados"/"legacy.wav";self.old.write_bytes(b"synthetic legacy bytes")
        self.key="a"*64
        self.work=self.root/"gerados"/(".r15-"+self.key);self.work.mkdir()
        (self.work/"checkpoint.json").write_text('{"segment":32}')
    def tearDown(self):self.temp.cleanup()
    def enable(self):
        with patch("mining_storage.shutil.disk_usage",return_value=types.SimpleNamespace(free=30*2**30)):
            return S.prepare(self.root,self.dest)
    def test_legacy_default_unchanged(self):
        self.assertEqual(S.output_root(self.root),self.root/"gerados")
        self.assertEqual(S.generated(self.root,"legacy.wav"),self.old)
        self.assertEqual(S.work(self.root,self.key),self.work)
    def test_new_outputs_external_no_copy(self):
        out=self.enable()
        self.assertTrue(out["enabled"])
        self.assertEqual(S.output_root(self.root),self.dest/"gerados")
        self.assertEqual(S.output_root(self.root,"hybrid_separation_jobs"),self.dest/"hybrid_separation_jobs")
        self.assertEqual(S.generated(self.root,"legacy.wav"),self.old)
        self.assertFalse((self.dest/"gerados"/"legacy.wav").exists())
        self.assertEqual(S.work(self.root,self.key),self.work)
        self.assertEqual(json.loads((self.work/"checkpoint.json").read_text()),{"segment":32})
        self.assertEqual(S.work(self.root,"b"*64,False),self.dest/"gerados"/(".r15-"+"b"*64))
    def test_reader_routes_legacy_new_and_collision_fails(self):
        self.enable()
        new=self.dest/"gerados"/"new.wav";new.write_bytes(b"synthetic new bytes")
        self.assertEqual(S.generated(self.root,"new.wav"),new)
        (self.dest/"gerados"/"legacy.wav").write_bytes(b"unexpected conflict")
        with self.assertRaises(ValueError):S.generated(self.root,"legacy.wav")
    def test_job_receipts_choose_existing_without_replay(self):
        self.enable()
        old=self.root/"hybrid_separation_jobs";new=self.dest/"hybrid_separation_jobs"
        (old/self.key).mkdir();(old/self.key/"status.json").write_text('{"state":"completed"}')
        a=types.SimpleNamespace(jobs=new,job_roots=(old,new),job_dir=lambda k:S.locate_in_roots((old,new),k,False))
        self.assertEqual(S.directory(a,self.key),old/self.key)
        self.assertEqual(S.directory(a,"b"*64),new/("b"*64))
        self.assertFalse((new/self.key).exists())
        (new/self.key).mkdir()
        with self.assertRaises(ValueError):S.directory(a,self.key)
    def test_traversal_and_owner_marker_rejected(self):
        self.enable()
        for x in ("../legacy.wav","/etc/passwd","C:relative","a\\b","NERAEL.wav"):
            with self.assertRaises(ValueError):S.generated(self.root,x,False)
        (self.dest/S.MARKER).write_text('{"schema":1,"data_root":"wrong"}')
        with self.assertRaises(ValueError):S.output_root(self.root)
    def test_disk_guard(self):
        self.enable()
        with patch("mining_storage.shutil.disk_usage",return_value=types.SimpleNamespace(free=9*2**30)):
            with self.assertRaises(OSError):S.ensure_free(self.root,self.dest)
    def test_queue_source_and_registry_two_roots(self):
        self.enable()
        from rms_incremental_r13 import Queue
        from hybrid_dsp_registry import SourceRegistry
        q=Queue.__new__(Queue);q.root=self.root
        new=self.dest/"gerados"/"new.wav";new.write_bytes(b"synthetic identity only")
        self.assertEqual(q.source("/gerados/legacy.wav"),self.old)
        self.assertEqual(q.source("/gerados/new.wav"),new)
        r=SourceRegistry(self.root/"gerados",additional_roots=(self.dest/"gerados",))
        r.register("new",new,hashlib.sha256(new.read_bytes()).hexdigest(),authorized=True)
        self.assertEqual(r.source_root(r.get("new")["path"]),new.parent)

    def test_real_backend_http_split_read(self):
        self.enable()
        import subprocess,sys,os
        new=self.dest/"gerados"/"new.wav";new.write_bytes(b"synthetic bytes for transport only")
        code=r"""
import backend,os
from pathlib import Path
root=Path(os.environ['ORFEU_DATA_DIR']); app=backend.app.test_client()
assert app.get('/gerados/legacy.wav').data==b'synthetic legacy bytes'
assert app.get('/gerados/new.wav').data==b'synthetic bytes for transport only'
assert backend._resolver_local('/gerados/new.wav').endswith('new.wav')
assert backend._resolver_local('/gerados/../orfeu_dados.json')==''
assert app.get('/gerados/../orfeu_dados.json').status_code==404
"""
        env={**os.environ,"ORFEU_DATA_DIR":str(self.root)}
        r=subprocess.run([sys.executable,"-c",code],cwd=Path(__file__).parent,env=env,capture_output=True,text=True,timeout=90)
        self.assertEqual(r.returncode,0,r.stdout+"\n"+r.stderr)

if __name__=="__main__":unittest.main()
