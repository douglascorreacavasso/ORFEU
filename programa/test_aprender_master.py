import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
import aprender_master as A
import qualidade_sonora as Q


class Mestre(unittest.TestCase):
    def test_abstencao_e_recomendacao(self):
        f={"lufs":-25.,"pico_dbtp":-2.,"folga_db":-5.,"faixa_momentanea":7.}
        m={"versao":A.VERSAO,"exemplos":[]}
        self.assertEqual(A.sugerir_medidas(f,m)["estado"],"abstencao")
        for i in (0,1):
            m["exemplos"].append({"id":str(i),"grupo":"um","features":f,
                                    "resultados":{"uniformizar":{"custo":6.},"nivelar":{"custo":2.}}})
        self.assertEqual(A.sugerir_medidas(f,m)["estado"],"abstencao")
        m["exemplos"][1]["grupo"]="dois"
        a=copy.deepcopy(m)
        self.assertEqual(A.sugerir_medidas(f,m)["modo"],"nivelar")
        self.assertEqual(m,a)
        for r in m['exemplos']:r["resultados"]["nivelar"]["custo"]=7
        self.assertEqual(A.sugerir_medidas(f,m)["modo"],"uniformizar")

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg ausente")
    def test_http_real_usa_medicoes_sem_salvar_audio(self):
        from prova_aprender_master import criar
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); biblioteca=p/"gerados";biblioteca.mkdir()
            sample=biblioteca/"sinal.wav";criar(sample,"seno","uniforme")
            original=sample.read_bytes()
            app=Flask(__name__)
            Q.registrar(app,lambda u:biblioteca/u.removeprefix("/gerados/"),biblioteca,
              lambda:shutil.which("ffmpeg"),lambda *a,**kw: self.fail("Uma sugestão não grava catálogo"))
            with patch.dict(os.environ,{'ORFEU_MASTER_MEMORIA':''}):
                c=app.test_client()
                self.assertEqual(c.post('/api/qualidade/sugerir-experimental',json={'url':'/gerados/sinal.wav'}).status_code,404)
            with patch.dict(os.environ,{'ORFEU_MASTER_MEMORIA':str(p/"dados")}):
                r=c.post('/api/qualidade/sugerir-experimental',json={'url':'/gerados/sinal.wav'})
                self.assertEqual(r.status_code,200,r.data)
                self.assertEqual(r.json['estado'],'abstencao')
                self.assertEqual(c.post('/api/qualidade/sugerir-experimental',json={'url':'/gerados/../sinal.wav'}).status_code,422)
            self.assertEqual(sample.read_bytes(),original)
            self.assertEqual(list(biblioteca.iterdir()),[sample])

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg ausente")
    def test_exemplo_native_persistencia_e_deduplicacao(self):
        from prova_aprender_master import criar
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);sample=p/"sinal.wav";criar(sample,"seno","uniforme")
            before=sample.read_bytes()
            a=A.registrar(shutil.which("ffmpeg"),sample,"g",p/"dados")
            b=A.registrar(shutil.which("ffmpeg"),sample,"g",p/"dados")
            self.assertTrue(a["novo"]);self.assertFalse(b["novo"])
            self.assertEqual(a["id"],b["id"])
            self.assertEqual(set(a["resultados"]),set(A.MODOS))
            with self.assertRaises(ValueError):A.registrar(shutil.which("ffmpeg"),sample,"outro",p/"dados")
            self.assertEqual(sample.read_bytes(),before)
            txt=(p/"dados"/"experiencias_master_v1.json").read_text()
            self.assertNotIn(str(sample),txt)
            self.assertEqual(len(json.loads(txt)["exemplos"]),1)
