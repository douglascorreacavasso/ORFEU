"""Run in an isolated ORFEU candidate checkout (real backend and native system)."""
import io
import hashlib
import json
import os
import platform
import sys
import wave
import unittest
os.environ.pop("ORFEU_DATA_DIR",None)
from backend import app

class SystemVoice(unittest.TestCase):
 def setUp(self):
    self.api=app.test_client()
    self.endpoint="/api/voz_sistema/sintetizar"
    self.headers={"X-Orfeu-Voz-Sistema":"1","Origin":"http://localhost"}
    self.base={"voz":"maria-pt-br","texto":"A oficina virtual tem um painel azul.","confirmado":True}
 def test_page_wired(self):
    for url, value in [
        ("/",b'id="orfeu-voz-sistema-link"'),
        ("/web/voz_sistema.html",b'id="voice-form"'),
        ("/web/voz_sistema.js",b'X-Orfeu-Voz-Sistema'),
    ]:
        with self.api.get(url) as res:
            self.assertEqual(res.status_code,200)
            self.assertIn(value,res.data)
 def test_reject_three_inputs_and_cross_origin(self):
    for patch in [{"voz":"modelo"}, {"texto":""}, {"confirmado":False}]:
        self.assertEqual(self.api.post(self.endpoint,json={**self.base,**patch},headers=self.headers).status_code,400)
    self.assertEqual(self.api.post(self.endpoint,json=self.base).status_code,403)
    self.assertEqual(self.api.post(self.endpoint,json=self.base,headers={**self.headers,"Origin":"http://externo.invalid"}).status_code,403)
    self.assertEqual(self.api.get("/api/voz_sistema/catalogo",environ_overrides={"REMOTE_ADDR":"192.0.2.1"}).status_code,403)
 @unittest.skipUnless(sys.platform=="win32","native Windows OneCore QA")
 def test_native_pair(self):
    r=self.api.get("/api/voz_sistema/catalogo")
    data=r.get_json()
    self.assertTrue(data["offline"])
    self.assertFalse(data["armazenamento"])
    self.assertEqual({x["id"] for x in data["vozes"]},{"daniel-pt-br","maria-pt-br"})
    results=[]
    for v in ["daniel-pt-br","maria-pt-br"]:
        r=self.api.post(self.endpoint,json={**self.base,"voz":v},headers=self.headers)
        self.assertEqual(r.status_code,200,r.get_json(silent=True))
        self.assertIn("no-store",r.headers["Cache-Control"])
        with wave.open(io.BytesIO(r.data),"rb") as w:
            self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth()),(22050,1,2))
            duration=w.getnframes()/22050
            self.assertGreater(duration,.5)
            self.assertLess(duration,8)
        results.append({"voz":v,"seconds":round(duration,3),"sha256":hashlib.sha256(r.data).hexdigest()})
    self.assertNotEqual(results[0]["sha256"],results[1]["sha256"])
    print(json.dumps({"windows":platform.release(),"python":platform.python_version(),"wav":results}))
if __name__=="__main__":unittest.main(verbosity=2)
