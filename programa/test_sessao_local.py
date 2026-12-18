import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from sessao_local import Sessions,Conflict,validate_visual
from backup_local import criar,verificar

class TestSessao(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.directory=self.root/"dados_aprendizado"
        self.db=Sessions(self.directory)
    def test_new_and_restart(self):
        self.assertEqual(self.db.read("midi")["revisao"],0)
        data={"notas":[60,64,67]}
        doc=self.db.write("midi",0,data)
        self.assertEqual(doc, Sessions(self.directory).read("midi"))
        self.assertEqual(self.db.write("midi",1,data)["revisao"],1)
        self.assertEqual(self.db.write("midi",1,{"notas":[]})["revisao"],2)
    def test_conflict(self):
        self.db.write("loops",0,{"bpm":120})
        with self.assertRaises(Conflict):Sessions(self.directory).write("loops",0,{"bpm":140})
        self.assertEqual(self.db.read("loops")["dados"],{"bpm":120})
    def test_failed_write_preserves(self):
        self.db.write("midi",0,{"notas":[60]})
        with patch("sessao_local.salvar_json",side_effect=OSError("disco cheio")):
            with self.assertRaises(OSError):self.db.write("midi",1,{"notas":[]})
        self.assertEqual(self.db.read("midi")["dados"],{"notas":[60]})
    def test_corrupt_does_not_overwrite(self):
        p=self.directory/"sessao_midi.json";p.write_text("{",encoding="utf-8")
        with self.assertRaises(ValueError):self.db.write("midi",0,{})
        self.assertEqual(p.read_text(),"{")
    def test_invalid_input(self):
        for name in ("../midi","inexistente"):
            with self.assertRaises(ValueError):self.db.write(name,0,{})
        for data in ({"x":float("nan")},{"x":"x"*(1024*1024+1)}):
            with self.assertRaises(ValueError):self.db.write("midi",0,data)
        self.assertEqual(self.db.read("midi")["revisao"],0)
    def test_visual(self):
        data={"orfeu_grande":"1","orfeu_tema":"suave","orfeu_tour_off":"1","orfeu_tour_visto_inicio":"1"}
        self.assertEqual(self.db.write("visual",0,data,validate_visual)["dados"],data)
        with self.assertRaises(ValueError):self.db.write("visual",1,{"orfeu_tema":"invalid"},validate_visual)
    def test_backup_contains_sessions(self):
        self.db.write("loops",0,{"bpm":120})
        r=criar(self.root)
        d=verificar(self.root/"gerados"/Path(r["url"]).name)
        self.assertIn("dados_aprendizado/sessao_loops.json",d["arquivos"])
    def test_abrupt_process_death_after_ack(self):
        code="from sessao_local import Sessions;import os,sys;Sessions(sys.argv[1]).write('midi',0,{'notas':[72]});os._exit(7)"
        r=subprocess.run([sys.executable,"-c",code,str(self.directory)],cwd=Path(__file__).parent)
        self.assertEqual(r.returncode,7)
        self.assertEqual(self.db.read("midi")["dados"],{"notas":[72]})

class TestSessaoAPI(unittest.TestCase):
    def test_api_midi_loop_visual(self):
        from flask import Flask
        from sessao_local import registrar
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);app=Flask(__name__);registrar(app,root/"dados",root)
            c=app.test_client()
            data={"projeto":{"tempo":500000,"compasso":[4,4],"notas":[{"inicio":0,"duracao":480,"nota":60,"canal":0,"velocidade":100}]},
                  "patches":{"0":{"onda":"triangulo"}},"onda":"seno","avancado":True}
            self.assertEqual(c.post("/api/sessao/midi",json={"revisao":0,"dados":data}).status_code,200)
            self.assertEqual(c.get("/api/sessao/midi").json["dados"]["projeto"],data["projeto"])
            self.assertEqual(c.post("/api/sessao/midi",json={"revisao":0,"dados":data}).status_code,409)
            data["projeto"]["notas"][0]["nota"]=999
            self.assertEqual(c.post("/api/sessao/midi",json={"revisao":1,"dados":data}).status_code,422)
            pads=[{"passos":[0]*16,"sample":None} for _ in range(6)]
            pads[0]["sample"]={"url":"/gerados/ausente.wav","identidade":"10:20","inicio_ms":0,"duracao_ms":40}
            self.assertEqual(c.post("/api/sessao/loops",json={"revisao":0,"dados":{"pads":pads}}).status_code,200)
            self.assertEqual(c.get("/api/sessao/loops").json["dados"]["pads"][0]["sample"],pads[0]["sample"])
            for key,val in [("orfeu_tema","suave"),("orfeu_tour_off","1")]:
                self.assertEqual(c.post("/api/sessao/visual",json={"dados":{key:val}}).status_code,200)
            self.assertEqual(c.get("/api/sessao/visual").json["dados"],{"orfeu_tema":"suave","orfeu_tour_off":"1"})
