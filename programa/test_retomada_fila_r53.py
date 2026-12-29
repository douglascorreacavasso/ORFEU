# -*- coding: utf-8 -*-
"""A fila retoma sozinha a música que ficou pela metade e pula a que não tem conserto."""
import json
import time
import unittest
from contextlib import closing
from unittest.mock import patch

import mining_pipeline_r15 as pipe
import test_mining_resume_r46 as fixture
from lazy_import_r44 import Queue, path_sig, now
from mining_resume_r46 import request_for, resource_failure, canon


class Retomada(fixture.ResumeTests):
    # só os casos novos: os do R46 já rodam no arquivo deles
    for _n in [n for n in dir(fixture.ResumeTests) if n.startswith("test_")]:
        locals()[_n] = None
    del _n

    def situacao(self, **st):
        key, _, d = request_for(self.adapter, self.chunks[2]["source_id"], "demucs")
        (d / "worker.log").write_text("carregando\n", encoding="utf8")
        (d / "status.json").write_bytes(canon({"job": key, **st}))
        return resource_failure(self.adapter, self.chunks[2]["source_id"], "demucs")

    def fila(self, extra=0):
        q = Queue(self.app, self.root, lambda: None, guard=lambda: None)
        self.app.extensions["lazy_import_r44"] = q
        with closing(q.conn()) as c, c:
            for n in range(1 + extra):
                p = self.source if n == 0 else self.root / ("outra%d.wav" % n)
                if n:
                    p.write_bytes(b"x" * 100)
                c.execute("INSERT INTO entries(id,path,path_key,name,ext,size,mtime,dev,inode,group_name,state,stage,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (str(n), str(p), str(p), p.name, ".wav", *path_sig(p), "", "interrupted" if n == 0 else "pending", "x", now(), now()))
        entrada = {**self.entry, "source_metadata": {}}
        q._existing = lambda d: entrada if d == self.key else None
        return q

    def rodar(self, q):
        with patch.object(pipe, "listar", return_value=[self.entry]), patch.object(pipe, "add_som"), patch.object(pipe, "guard"), \
                patch("psutil.cpu_percent", return_value=5.0), patch("psutil.virtual_memory", return_value=type("R", (), {"available": 12 * 2**30})()), \
                patch("audio_banks_r32.ingest", return_value=6), patch.object(type(self.app.extensions["rms_incremental"]), "start", create=True, new=lambda s: None):
            q.start()
            fim = time.time() + 40
            while time.time() < fim and q.worker:
                time.sleep(.1)
        self.assertIsNone(q.worker)
        with closing(q.conn()) as c:
            return {r["id"]: r["state"] for r in c.execute("SELECT id,state FROM entries")}, q

    def test_tempo_esgotado_e_programa_fechado_podem_repetir(self):
        self.assertTrue(self.situacao(state="timeout", actual_worker_alive=False, reason="worker timeout"))
        self.assertTrue(self.situacao(state="running", actual_worker_alive=True, pid=2**22 + 5, heartbeat=time.time()))

    def test_processo_ainda_vivo_nao_repete(self):
        import os
        self.assertIsNone(self.situacao(state="running", actual_worker_alive=True, pid=os.getpid(), heartbeat=time.time()))

    def test_fila_retoma_a_musica_que_estourou_o_tempo(self):
        self.situacao(state="timeout", actual_worker_alive=False, reason="worker timeout")
        r, q = self.rodar(self.fila())
        self.assertEqual(r, {"0": "duplicate"} if r["0"] == "duplicate" else {"0": "complete"})
        self.assertEqual(self.adapter.calls, [(self.chunks[2]["source_id"], "demucs")])   # não refez o que estava pronto
        prova = next((self.jobs / ".r46-resource-attempts").glob("*/attempt-*/retry-archive-receipt.json"))
        self.assertEqual(json.loads(prova.read_bytes())["reason"], "worker_timeout")

    def test_sem_conserto_pula_e_segue_a_fila(self):
        self.situacao(state="blocked", actual_worker_alive=False, reason="ValueError")
        r, q = self.rodar(self.fila(extra=2))
        self.assertEqual(r["0"], "blocked")
        self.assertNotIn("pending", r.values())
        with closing(q.conn()) as c:
            self.assertEqual(q.mode(c), "complete")

    def test_medidas_ficam_para_o_fim_e_terminam_sozinhas(self):
        self.situacao(state="timeout", actual_worker_alive=False, reason="worker timeout")
        vistos, medir = [], pipe.Pipeline.medir
        def espia(p, k):
            with closing(q0.conn()) as c:
                vistos.append((p.jobs[k]["analytics_state"], c.execute("SELECT count(*) FROM entries WHERE state='pending'").fetchone()[0]))
            return medir(p, k)
        q0 = self.fila(extra=1)
        with patch.object(pipe.Pipeline, "medir", espia):
            r, q = self.rodar(q0)
        self.assertEqual(vistos, [("pending_resources", 0)])      # só depois de não haver música esperando
        self.assertTrue(self.app.extensions["r15_pipeline"].jobs[self.key]["analytics_state"].startswith("complete"))


if __name__ == "__main__":
    unittest.main()
