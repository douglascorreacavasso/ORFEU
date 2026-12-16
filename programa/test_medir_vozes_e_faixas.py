import tempfile,unittest,wave,json
from pathlib import Path
import numpy as np
from medir_vozes_e_faixas import analyse,compare_stems,pitch_compare,GROUPS,SR

class DeepAuditTest(unittest.TestCase):
    def test_vocal_pitch_and_groups(self):
        x=np.arange(SR*2)/SR
        def stems(hz,group):
            r={k:np.zeros_like(x) for k in GROUPS}
            r["vocals"]=.3*np.sin(2*np.pi*hz*x)
            r[group]=.15*np.sin(2*np.pi*130*x)
            return r
        a=analyse(stems(440,"bass"),SR);b=analyse(stems(440,"guitar"),SR)
        c=analyse(stems(493.883,"bass"),SR)
        same=compare_stems(a,b);other=compare_stems(a,c)
        self.assertGreater(same["melodia"]["proporcao_ate_50_cents"],.95)
        self.assertGreater(other["melodia"]["erro_mediano_cents"],150)
        self.assertEqual(same["sobreposicao_grupos"],0.)
        self.assertEqual(other["sobreposicao_grupos"],1.)
        self.assertIsNone(pitch_compare(np.full(40,np.nan),np.full(40,np.nan))["erro_mediano_cents"])
    def test_pitch_timeline_keeps_gaps(self):
        from medir_vozes_e_faixas import pitch_timeline
        from provas_clonagem import melody_chart
        a=np.r_[np.full(25,440.),np.full(25,np.nan),np.full(25,440.)]
        b=np.r_[np.full(25,440.),np.full(25,440.),np.full(25,493.883)]
        timeline=pitch_timeline(a,b)
        self.assertEqual(timeline[0]["erro_cents"],0.)
        self.assertIsNone(timeline[1]["original"])
        self.assertIsNone(timeline[1]["erro_cents"])
        self.assertAlmostEqual(timeline[2]["erro_cents"],200.,places=0)
        html=melody_chart(timeline)
        self.assertIn('data-time="1.0"',html)
        self.assertIn("Lacunas",html)
        self.assertNotIn('data-time="0.5"',html)
    def test_deep_audit_persists_without_altering_files(self):
        import imageio_ffmpeg
        from provas_clonagem import audit_row,digest
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key="b"*64;folder=root/"musicas"/key;folder.mkdir(parents=True)
            x=np.arange(SR)/SR
            def wav(name,hz):
                p=folder/name
                with wave.open(str(p),"wb") as f:
                    f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR)
                    f.writeframes((5000*np.sin(2*np.pi*hz*x)).astype("<i2").tobytes())
                return {"arquivo":name,"sha256":digest(p)}
            orig=wav("original.wav",440);candidate=wav("candidata.wav",493.883)
            manifest=folder/"manifest.json";manifest.write_text(json.dumps({"id":key,"nome":"teste","celulas":{"original":{"audios":[orig]},"instrumentos":{"audios":[candidate]}}}))
            def fake(path):
                r={k:np.zeros_like(x) for k in GROUPS}
                r["vocals"]=.3*np.sin(2*np.pi*(440 if path.name=="original.wav" else 493.883)*x)
                r["bass" if path.name=="original.wav" else "guitar"]=.15*np.sin(2*np.pi*130*x)
                return r,SR
            audit_row(root,key,imageio_ffmpeg.get_ffmpeg_exe(),deep=True,separator=fake)
            item=json.loads(manifest.read_text())["celulas"]["instrumentos"]["audios"][0]
            self.assertIn("melodia",item["medidas_separadas"])
            self.assertIn("melodia_50_cents",item["triagem"]["falhas"])
            self.assertEqual(item["triagem"]["estado"],"reprovada na triagem")
            self.assertTrue((folder/"historico_avaliacoes.json").is_file())
            audit_row(root,key,imageio_ffmpeg.get_ffmpeg_exe(),deep=False)
            updated=json.loads(manifest.read_text())["celulas"]["instrumentos"]["audios"][0]
            self.assertEqual(updated["medidas_separadas"],item["medidas_separadas"])
            self.assertEqual(updated["triagem"],item["triagem"])
            history=json.loads((folder/"historico_avaliacoes.json").read_text())
            self.assertEqual(len(history["episodios"]),1)
            self.assertEqual(item["medidas_separadas"]["sobreposicao_grupos"],0.)
            self.assertEqual(digest(folder/"candidata.wav"),candidate["sha256"])
            self.assertIn("Melodia vocal", (root/"index.html").read_text())
            self.assertIn("Trajetória de notas vocais", (root/"index.html").read_text())
            self.assertTrue(item["medidas_separadas"]["linha_melodica"])
            self.assertEqual(len(item["faixas_auditoria"]),6)
            for stem in item["faixas_auditoria"]:
                path=folder/stem["arquivo"]
                self.assertEqual(digest(path),stem["sha256"])
                with wave.open(str(path),"rb") as wavfile:
                    self.assertEqual(wavfile.getnframes(),SR)
                    self.assertEqual(wavfile.getframerate(),SR)
            self.assertIn("Ouvir faixas separadas", (root/"index.html").read_text())
            from provas_clonagem import archive
            import zipfile
            with zipfile.ZipFile(archive(root)) as z:
                self.assertIn("musicas/"+key+"/"+item["faixas_auditoria"][0]["arquivo"],z.namelist())
if __name__=="__main__":unittest.main()
