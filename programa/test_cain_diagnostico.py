import hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import cain_diagnostico as C

class TestSynthetic(unittest.TestCase):
    def test_exact_cain(self):
        m=json.loads((C.ENGINE/"MANIFEST.json").read_text())
        self.assertGreaterEqual(len(m),30)
        for k,v in m.items():self.assertEqual(hashlib.sha256((C.ENGINE/k).read_bytes()).hexdigest(),v,k)
        p=C.candidates("weak-impulses")
        self.assertEqual(len(p),3)
        self.assertEqual(len(set(w for w,z in p)),3)
        self.assertEqual(len(set(z for w,z in p)),3)
    def test_dev_pos_negative_duplicate_restart(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=C.calibrate(p,"weak-impulses",37)
            self.assertEqual(a["status"],"cain_calibrated")
            self.assertEqual(a["baseline"],[0,0,6])
            self.assertEqual(a["new_receipts"],3)
            self.assertEqual([r["label"] for r in a["candidates"]],[1,1,0])
            self.assertEqual(a["neural"]["samples"],3)
            self.assertFalse(a["neural"]["productionScoring"])
            self.assertEqual(a["neural"]["status"],"cold_start")
            a2=C.calibrate(p,"weak-impulses",37)
            self.assertEqual(a2["new_receipts"],0)
            self.assertEqual(a2["neural"]["samples"],3)
            self.assertTrue(a2["ranking_previous"]["weak-impulses"])
            self.assertEqual(a2["graph"],a["graph"])
            b=C.calibrate(p,"offset-impulses",38)
            self.assertEqual(b["neural"]["samples"],6)
            self.assertEqual(b["neural"]["cycles"],2)
            with closing(sqlite3.connect(p/"orfeu-cain-r24-diagnostic.sqlite")) as db,db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone()[0],6)
                self.assertEqual(db.execute("SELECT count(*) FROM state").fetchone()[0],2)
    def test_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);C.calibrate(p,"weak-impulses",37)
            with closing(sqlite3.connect(p/"orfeu-cain-r24-diagnostic.sqlite")) as db,db:
                row=db.execute("SELECT evidence,digest FROM receipts LIMIT 1").fetchone()
                e=json.loads(row[0]);e["label"]=1-e["label"]
                db.execute("UPDATE receipts SET evidence=? WHERE digest=?",(json.dumps(e),row[1]))
            with self.assertRaises(ValueError):C.calibrate(p,"offset-impulses",38)
    def test_control_and_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=C.calibrate(p,"noise-control",39)
            self.assertEqual(a["status"],"native_reference_passed")
            self.assertEqual(a["baseline"],[0,0,0])
            self.assertEqual(list(p.iterdir()),[])
            with patch.object(C,"candidates",side_effect=RuntimeError("unavailable")):
                b=C.calibrate(p,"weak-impulses",37)
                self.assertEqual(b["status"],"cain_unavailable")
                self.assertEqual(list(p.iterdir()),[])
            with self.assertRaises(ValueError):C.calibrate(p,"any-audio-path",37)
            with self.assertRaises(ValueError):C.calibrate(p,"weak-impulses",True)
    def test_profile_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);host=p/"host.sqlite";host.write_bytes(b"unchanged host")
            a=C.calibrate(p/"A","weak-impulses",37)
            b=C.calibrate(p/"B","offset-impulses",38)
            self.assertEqual(a["neural"]["samples"],3)
            self.assertEqual(b["neural"]["samples"],3)
            self.assertEqual(host.read_bytes(),b"unchanged host")
    def test_blind_fixed_holdout(self):
        # Predeclared distinct seed range; never train or persist holdout into models.
        results=[]
        for case in ("weak-impulses","offset-impulses"):
            plans=C.candidates(case)
            for seed in range(100,108):
                rows=[C.evidence(case,seed,*p,1) for p in plans]
                results.append({"case":case,"seed":seed,"baseline":rows[0]["baseline"],"results":[r["result"] for r in rows],"pass":[r["label"] for r in rows]})
        # Report actual rates, no claiming success across all signal types.
        qualified=sum(any(r["pass"]) for r in results)
        baseline=sum(C.pass_quality(r["baseline"]) for r in results)
        print("HOLDOUT",json.dumps({"rows":len(results),"evaluations":len(results)*3,"baseline_valid":baseline,"any_candidate_valid":qualified,"candidate_valid":sum(sum(r["pass"]) for r in results),"fixed_41_5_valid":sum(r["pass"][1] for r in results),"raw":results},separators=(",",":")))
        self.assertEqual(baseline,0)
        self.assertGreaterEqual(qualified,12)
    def test_http(self):
        try:from flask import Flask
        except ImportError:self.skipTest("Flask absent locally; required in dedicated CI")
        from qualidade_diagnostico import registrar_calibracao_sintetica
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);app=Flask(__name__);registrar_calibracao_sintetica(app,p)
            with app.test_client() as client:
                route="/api/qualidade/calibracao-cain-sintetica"
                self.assertEqual(client.post(route,json={"path":"private.wav"}).status_code,422)
                self.assertEqual(client.post(route,json={"case":"noise-control","seed":101}).json["status"],"native_reference_passed")
                a=client.post(route,json={"case":"weak-impulses","seed":37})
                self.assertEqual(a.status_code,200)
                self.assertEqual(a.json["neural"]["samples"],3)
                self.assertTrue(a.json["synthetic_only"])
        self.assertEqual(client.get(route).status_code,405)
if __name__=="__main__":unittest.main(verbosity=2)


