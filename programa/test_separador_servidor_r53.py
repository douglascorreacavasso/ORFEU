# -*- coding: utf-8 -*-
"""O separador num processo só: reaproveita o processo, volta depois de queda, respeita o tempo e cai para o modo antigo."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import separation_external_adapter as A

sys.path.insert(0, str(Path(__file__).parent / "separation_worker_src"))

SERVIDOR = '''
import sys,json,os,pathlib,time
print(json.dumps({"pronto":True}),flush=True)
for l in sys.stdin:
    d=pathlib.Path(l.strip());(d/"worker.log").open("x").close();modo=json.loads((d/"request.json").read_text())["modo"]
    if modo=="cai":os._exit(3)
    if modo=="demora":time.sleep(30)
    print(json.dumps({"job":d.name,"rc":1 if modo=="erro" else 0}),flush=True)
'''


class Fila(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        r = Path(self.t.name)
        for n in ("jobs", "w"):
            (r / n).mkdir()
        (r / "w" / "separation_server.py").write_text(SERVIDOR)
        (r / "w" / "separation_worker.py").write_text("import sys,pathlib;(pathlib.Path(sys.argv[1])/'antigo').touch()")
        self.a = a = A.Adapter.__new__(A.Adapter)
        a.jobs, a.worker, a.runpath, a.servidor, a.sem_servidor = r / "jobs", r / "w", Path(sys.executable), None, False
        a.registry = type("R", (), {"get": staticmethod(lambda i: {})})
        a.status = lambda: {"demucs_local": True, "vad_local": True}
        a.verify = lambda d, q: {}

    def tearDown(self):
        if self.a.servidor:
            self.a.servidor.kill()
            self.a.servidor.wait()
            self.a.servidor.stdin.close()
        self.t.cleanup()

    def pedido(self, nome, modo="bom"):
        d = self.a.jobs / nome
        d.mkdir()
        q = {"id": nome, "operation": "demucs", "source_id": "x", "modo": modo}
        (d / "request.json").write_text(json.dumps(q))
        self.a._execute(d, q)
        return json.loads((d / "status.json").read_text())

    def test_um_processo_para_varios_trechos_e_volta_depois_de_cair(self):
        self.assertEqual(self.pedido("a")["state"], "completed")
        pid = self.a.servidor.pid
        self.assertEqual(self.pedido("b")["state"], "completed")
        self.assertEqual(self.a.servidor.pid, pid)
        self.assertEqual(self.pedido("c", "erro")["state"], "blocked")
        self.assertEqual(self.pedido("d", "cai")["state"], "blocked")
        self.assertEqual(self.pedido("e")["state"], "completed")
        self.assertNotEqual(self.a.servidor.pid, pid)

    def test_processo_que_fechou_por_ociosidade_abre_de_novo(self):
        self.pedido("a")
        self.a.servidor.stdin.close()
        self.a.servidor.wait()
        self.assertEqual(self.pedido("b")["state"], "completed")

    def test_tempo_esgotado(self):
        relogio = time.monotonic
        t0 = relogio()
        with patch.object(A.time, "monotonic", lambda: t0 + (relogio() - t0) * 200):
            self.assertEqual(self.pedido("a", "demora")["state"], "timeout")
        self.assertEqual(self.pedido("b")["state"], "completed")

    def test_sem_servidor_usa_o_modo_antigo(self):
        (self.a.worker / "separation_server.py").write_text("raise SystemExit(1)")
        for n in ("a", "b"):
            self.assertEqual(self.pedido(n)["state"], "completed")
            self.assertTrue((self.a.jobs / n / "antigo").exists())
        self.assertTrue(self.a.sem_servidor)


class Servidor(unittest.TestCase):
    def test_atende_registra_erro_e_para_no_fim_da_entrada(self):
        import separation_server as S
        with tempfile.TemporaryDirectory() as t:
            jobs = []
            for n in ("a", "b"):
                d = Path(t) / n
                d.mkdir()
                (d / "request.json").write_text(json.dumps(dict(schema=1, id=n, source_id="s", source_root="r", source_path="p", source_sha256="h", operation="vad", confirmed=True)))
                jobs.append(str(d) + "\n")

            def atender(j):
                if j.name == "a":
                    raise RuntimeError("resource guard")
            r = []
            S.servir(iter(jobs), r.append, atender)
            self.assertEqual(r, [{"job": "a", "rc": 1}, {"job": "b", "rc": 0}])
            self.assertTrue((Path(t) / "a" / "worker.log").read_text().strip().endswith("RuntimeError: resource guard"))
            sem_fim, solta = os.pipe()
            ini = time.time()
            with os.fdopen(sem_fim) as f:
                S.servir(f, r.append, atender, ocioso=.2)
                self.assertLess(time.time() - ini, 5)
                os.close(solta)
                time.sleep(.05)

    def test_placa_so_com_folga(self):
        import separation_server as S
        from types import SimpleNamespace as N
        placa = lambda tem, livre: N(cuda=N(is_available=lambda: tem, mem_get_info=lambda: (livre, 12 * 2**30)))
        self.assertEqual([S.escolher(placa(True, 10 * 2**30)), S.escolher(placa(True, 2**30)), S.escolher(placa(False, 0))], ["cuda", "cpu", "cpu"])

    def test_arquivos_conferem_com_os_codigos(self):
        for n, h in A.WORKER_PINS.items():
            self.assertEqual(A.sha(Path(__file__).parent / "separation_worker_src" / n), h, n)


if __name__ == "__main__":
    unittest.main()
