"""Regressão da integração local, usando somente senoides procedurais."""
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from flask import Flask

import qualidade_sonora
from triagem_neural import carregar, avaliar


class TestTriagemNeural(unittest.TestCase):
    def test_modelo_validado_e_abstencao(self):
        m=carregar()
        self.assertEqual(m["w"].shape,(8,12))
        self.assertEqual(avaliar(np.ones(8)*100,m)["estado"],"abster")
        self.assertFalse(avaliar(m["mean"],m)["aplicou_efeito"])
    def test_route_nativa_sem_escrita(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            name="sintetico.wav"
            p=root/name
            t=np.arange(20000)/16000.
            sf.write(p,.07*np.sin(2*np.pi*220*t)+.12*np.sin(2*np.pi*27*t),16000)
            initial=hashlib.sha256(p.read_bytes()).hexdigest()
            a=Flask(__name__)
            qualidade_sonora.registrar(a,lambda url:root/url.split("/")[-1],root,lambda:None,lambda *args:None)
            c=a.test_client()
            route="/api/qualidade/triagem-neural"
            self.assertEqual(c.post(route,json={"url":"/gerados/"+name}).status_code,400)
            resp=c.post(route,json={"url":"/gerados/"+name,"consentimento_triagem":True})
            self.assertEqual(resp.status_code,200,resp.get_json())
            self.assertFalse(resp.json["aplicou_efeito"])
            self.assertEqual(resp.json["segundos_lidos"],1.25)
            self.assertEqual(c.post(route,json={"url":"/gerados/../"+name,"consentimento_triagem":True}).status_code,422)
            self.assertEqual([x.name for x in root.iterdir()],[name])
            self.assertEqual(initial,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=="__main__":unittest.main()
