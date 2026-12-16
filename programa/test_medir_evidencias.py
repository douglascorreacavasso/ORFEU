import unittest
import numpy as np
from medir_evidencias import describe,compare,text_score,SR

class MedidasTest(unittest.TestCase):
    def test_harmonia_ataques_e_duracao(self):
        t=np.arange(2*SR)/SR
        env=np.where((t%.5)<.18,np.exp(-((t%.5)/.09)),0.)
        a=.3*np.sin(2*np.pi*440*t)*env
        b=.2*np.sin(2*np.pi*440*t)*env
        c=.3*np.sin(2*np.pi*622.25*t)*env
        ref=describe(a);same=compare(ref,describe(b));other=compare(ref,describe(c))
        self.assertGreater(same["similaridade_harmonica"],other["similaridade_harmonica"])
        self.assertGreater(same["correlacao_ataques"],.9)
        self.assertFalse(same["pcm_identico"])
        self.assertTrue(compare(ref,describe(a))["pcm_identico"])
        short=compare(ref,describe(a[:SR]))
        self.assertEqual(short["diferenca_duracao_s"],-1.)
        self.assertLess(short["cobertura_ativa"],.6)
        self.assertEqual(same["identidade_vocal"],"não medida")
        with self.assertRaises(ValueError):describe(np.zeros(SR))
    def test_letra(self):
        self.assertEqual(text_score("Olá mundo","olá mundo!"),1.)
        self.assertIsNone(text_score("Olá",""))
        self.assertLess(text_score("um dois três","três dois um"),1.)
    def test_auditoria_real_sem_regerar(self):
        import tempfile,json,wave
        import imageio_ffmpeg
        from pathlib import Path
        from provas_clonagem import audit_row,digest
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key="a"*64;folder=root/"musicas"/key;folder.mkdir(parents=True)
            def wav(name,hz):
                p=folder/name
                with wave.open(str(p),"wb") as f:
                    f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR)
                    f.writeframes((5000*np.sin(2*np.pi*hz*np.arange(SR)/SR)).astype("<i2").tobytes())
                return {"arquivo":name,"sha256":digest(p)}
            original=wav("original.wav",440);same=wav("copia.wav",440);different=wav("outra.wav",620)
            broken=wav("alterada.wav",880)
            (folder/"alterada.wav").write_bytes(b"corrompido")
            row={"id":key,"nome":"teste","celulas":{"original":{"audios":[original]},"voz_a":{"audios":[same]},
                "pt":{"audios":[different]},"voz_b":{"audios":[broken]}}}
            manifest=folder/"manifest.json";manifest.write_text(json.dumps(row))
            before=digest(folder/"original.wav")
            result=audit_row(root,key,imageio_ffmpeg.get_ffmpeg_exe())
            self.assertEqual(result,{"integridade_ok":3,"falhas":1,"repetidos":1,
                                     "triagem":{"reprovada na triagem":3},"episodios_locais":3})
            saved=json.loads(manifest.read_text())
            self.assertTrue(saved["celulas"]["voz_a"]["audios"][0]["medidas"]["pcm_identico"])
            self.assertIn("Hash divergente",saved["celulas"]["voz_b"]["audios"][0]["integridade"])
            self.assertEqual(before,digest(folder/"original.wav"))
            self.assertIn("PCM repetido", (root/"index.html").read_text())
if __name__=="__main__":unittest.main()
