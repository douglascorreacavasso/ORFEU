import math
import tempfile
import wave
import struct
import unittest
from pathlib import Path
import imageio_ffmpeg
from editor_musical import intervalo, ganho, duracao, colar_regiao, efeito_regiao, substituir_pista, _pcm, montar_deltas, sintetizar_notas, camada_guia, destino_referencia, cadeia_efeitos

def tone(path, freq=220, seconds=3):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h",int(7000*math.sin(2*math.pi*freq*i/16000))) for i in range(16000*seconds)))

class EditorTest(unittest.TestCase):
    def test_intervalo(self):
        self.assertEqual(intervalo({"inicio":1,"fim":2},3),(1,2))
        for a,b in [(2,1),(-1,2),(0,5),(float("nan"),2)]:
            with self.assertRaises(ValueError):intervalo({"inicio":a,"fim":b},3)
    def test_ganho_real_preserva_original(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"a.wav";dst=Path(d)/"b.wav";tone(src);original=src.read_bytes()
            ff=imageio_ffmpeg.get_ffmpeg_exe();self.assertAlmostEqual(duracao(ff,src),3,places=2)
            ganho(ff,src,dst,1,2,-12)
            self.assertEqual(src.read_bytes(),original)
            with wave.open(str(dst)) as w:s=struct.unpack("<"+"h"*w.getnframes(),w.readframes(w.getnframes()))
            def rms(a,b):return math.sqrt(sum(x*x for x in s[a:b])/(b-a))
            self.assertLess(rms(18000,28000),rms(1000,10000)*.35)
            self.assertAlmostEqual(rms(35000,45000)/rms(1000,10000),1,places=2)
    def test_colagem_preserva_fora_da_regiao(self):
        import numpy as np
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"a.wav";candidate=Path(d)/"b.wav";dst=Path(d)/"c.wav"
            tone(src,220);tone(candidate,660)
            ff=imageio_ffmpeg.get_ffmpeg_exe()
            colar_regiao(ff,src,candidate,dst,1,2,sr=16000)
            def pcm(p):
                return np.frombuffer(subprocess.check_output([ff,"-v","error","-i",str(p),"-ar","16000","-ac","2","-f","f32le","pipe:1"]),dtype="<f4").reshape(-1,2)
            a,b,c=pcm(src),pcm(candidate),pcm(dst)
            self.assertTrue(np.array_equal(a[:16000],c[:16000]))
            self.assertTrue(np.array_equal(a[32000:],c[32000:]))
            self.assertTrue(np.array_equal(b[16500:31500],c[16500:31500]))
            self.assertEqual(len(a),len(c))
    def test_efeitos_e_pista_preservam_fora_da_selecao(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"mix.wav";stem=Path(d)/"stem.wav";dst=Path(d)/"out.wav"
            tone(src,220);tone(stem,440)
            ff=imageio_ffmpeg.get_ffmpeg_exe();a=_pcm(ff,src,16000);s=_pcm(ff,stem,16000)
            for op,value in [("mute",0),("gain",-6),("fade_in",0),("fade_out",0),("reverse",0),("lowpass",1200),("highpass",200),("eq_low",3),("eq_high",-3),("compress",-22),("denoise",12),("deesser",0),("normalize",-3),("pan",.5)]:
                with self.subTest(op=op):
                    efeito_regiao(ff,src,dst,1,2,op,value,stem,sr=16000)
                    b=_pcm(ff,dst,16000)
                    self.assertEqual(len(b),len(a));self.assertTrue(np.array_equal(a[:16000],b[:16000]));self.assertTrue(np.array_equal(a[32000:],b[32000:]))
                    self.assertTrue(np.isfinite(b).all())
            efeito_regiao(ff,src,dst,1,2,"mute",0,stem,sr=16000)
            b=_pcm(ff,dst,16000)
            np.testing.assert_allclose(b[16500:31500],a[16500:31500]-s[16500:31500],atol=1e-7)
            efeito_regiao(ff,src,dst,1,2,"export",0,stem,sr=16000)
            self.assertEqual(len(_pcm(ff,dst,16000)),16000)
            with self.assertRaises(ValueError):efeito_regiao(ff,src,dst,1,2,"gain",999,stem,sr=16000)
    def test_substituir_pista_por_delta(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"mix.wav";stem=Path(d)/"stem.wav";new=Path(d)/"new.wav";dst=Path(d)/"out.wav"
            tone(src,220);tone(stem,440);tone(new,660)
            ff=imageio_ffmpeg.get_ffmpeg_exe();substituir_pista(ff,src,stem,new,dst,1,2,sr=16000)
            a,s,n,b=[_pcm(ff,x,16000) for x in (src,stem,new,dst)]
            self.assertTrue(np.array_equal(a[:16000],b[:16000]));self.assertTrue(np.array_equal(a[32000:],b[32000:]))
            np.testing.assert_allclose(b[16500:31500],a[16500:31500]+n[16500:31500]-s[16500:31500],atol=1e-7)
    def test_montagem_multiplas_pistas(self):
        import numpy as np
        x=np.zeros((100,2),dtype=np.float32)
        a={"lo":5,"hi":20,"alvo":"vocals","delta":np.ones((15,2),np.float32)*.1}
        b={"lo":15,"hi":25,"alvo":"drums","delta":np.ones((10,2),np.float32)*.2}
        c={"lo":50,"hi":52,"alvo":"piano","delta":np.ones((2,2),np.float32)*.3}
        y=montar_deltas(x,[a,b,c])
        np.testing.assert_allclose(y[15:20],.3);np.testing.assert_array_equal(y[25:50],x[25:50])
        np.testing.assert_array_equal(y[52:],x[52:])
        with self.assertRaises(ValueError):montar_deltas(x,[a,{**b,"alvo":"vocals"}])
        with self.assertRaises(ValueError):montar_deltas(x,[a,{**b,"alvo":"mix"}])
    def test_guia_notas_destino(self):
        import numpy as np
        sr=8000
        guide=sintetizar_notas([(0,.5,69,127,0),(.5,1,72,127,0)],1,sr)
        x=np.zeros((4*sr,2),dtype=np.float32)
        self.assertEqual(destino_referencia({"destino":"final"},4,1),(3,4))
        y=camada_guia(x,guide,1,3,sr)
        self.assertTrue(np.array_equal(x[:sr],y[:sr]))
        self.assertTrue(np.array_equal(x[3*sr:],y[3*sr:]))
        self.assertTrue(np.array_equal(y[sr+200:2*sr-200],y[2*sr+200:3*sr-200]))
        spectrum=np.abs(np.fft.rfft(guide[400:3600,0]));freq=np.argmax(spectrum)*sr/3200
        self.assertAlmostEqual(freq,440,delta=3)
    def test_cadeia_multiplos_efeitos(self):
        import numpy as np
        x=np.ones((8000,2),np.float32)*.1
        ff=imageio_ffmpeg.get_ffmpeg_exe()
        y=cadeia_efeitos(ff,x,[{"op":"gain","valor":-6},{"op":"gain","valor":-6}],8000)
        np.testing.assert_allclose(y,x*10**(-12/20),atol=1e-6)
    def test_extracao_real_melodia_monofonica(self):
        import numpy as np
        from midi_orfeu import notas_melodia
        sr=22050
        y=np.concatenate([.2*np.sin(2*np.pi*f*np.arange(sr)/sr) for f in (440,523.251)])
        notes=notas_melodia(y,sr)
        self.assertTrue(any(n[2]==69 for n in notes),notes)
        self.assertTrue(any(n[2]==72 for n in notes),notes)
    def test_projeto_reabre_com_patches_e_pistas_apos_restart(self):
        from flask import Flask, jsonify
        from editor_musical import registrar
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);src=base/"mix.wav";stem=base/"stem.wav"
            tone(src,220);tone(stem,440)
            def resolve(u):
                if not isinstance(u,str) or not u.startswith("/gerados/"):return ""
                p=(base/u[len("/gerados/"):]).resolve()
                return str(p) if p.is_relative_to(base) and p.is_file() else ""
            calls=[]
            def separate(url):
                calls.append(url)
                return {"faixas":[{"nome":"vocals","url":"/gerados/stem.wav"}]}
            def app():
                a=Flask(__name__)
                registrar(a,resolve,base,imageio_ffmpeg.get_ffmpeg_exe,separate,
                          lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None,transcrever=lambda _:[])
                return a.test_client()
            root="/api/editor_musical/"
            c=app();url="/gerados/mix.wav"
            self.assertEqual(c.post(root+"analisar",json={"url":url}).status_code,200)
            payload={"url":url,"inicio":.5,"fim":1.5,"alvo":"vocals","faixa":"/gerados/stem.wav",
                     "instrucao":"","letra":"","estilo":"","efeitos":[{"op":"gain","valor":-6}]}
            pre=c.post(root+"preescuta",json=payload)
            self.assertEqual(pre.status_code,200,pre.json)
            m={"id":1,"color":"#5ce1e6","payload":payload,"preview":pre.json,"approved":True}
            saved=c.post(root+"projeto",json={"url":url,"acao":"salvar","marcacoes":[m]})
            self.assertTrue(saved.json["marcacoes"][0]["approved"],saved.json)
            # New Flask app: no in-memory cache or previous client.
            c=app()
            self.assertEqual(c.post(root+"analisar",json={"url":url}).status_code,200)
            self.assertEqual(len(calls),1)
            recovered=c.post(root+"projeto",json={"url":url,"acao":"abrir"}).json["marcacoes"]
            self.assertTrue(recovered[0]["approved"])
            pid=pre.json["id"]
            combined=c.post(root+"escutar_conjunto",json={"url":url,"inicio":.7,"fim":1.2,"patches":[pid]})
            self.assertEqual(combined.status_code,200,combined.json)
            self.assertEqual(len(_pcm(imageio_ffmpeg.get_ffmpeg_exe(),resolve(combined.json["url"]),44100)),22050)
            m["payload"]={**payload,"efeitos":[{"op":"gain","valor":-12}]}
            saved=c.post(root+"projeto",json={"url":url,"acao":"salvar","marcacoes":[m]})
            self.assertFalse(saved.json["marcacoes"][0]["approved"])
            self.assertIsNone(saved.json["marcacoes"][0]["preview"])
            # A different source fingerprint must not recover an old project.
            tone(src,330,seconds=4)
            self.assertEqual(c.post(root+"projeto",json={"url":url,"acao":"abrir"}).json["marcacoes"],[])
    def test_plano_referencias_recuperado_e_validado_apos_restart(self):
        from flask import Flask, jsonify
        from editor_musical import registrar
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);src=base/"mix.wav";tone(src,220,seconds=4)
            def resolve(u):
                if not isinstance(u,str) or not u.startswith("/gerados/"):return ""
                p=(base/u[len("/gerados/"):]).resolve()
                return str(p) if p.is_relative_to(base) and p.is_file() else ""
            def app():
                a=Flask(__name__)
                registrar(a,resolve,base,imageio_ffmpeg.get_ffmpeg_exe,lambda _:{"faixas":[]},
                          lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None)
                return a.test_client()
            root="/api/editor_musical/";c=app()
            def rec(a,b):
                res=c.post(root+"referencia",json={"url":"/gerados/mix.wav","inicio":a,"fim":b,"tipo":"ritmo","modo":"inspirar"})
                self.assertEqual(res.status_code,200,res.json)
                return res.json
            x,y=rec(0,1),rec(1,2)
            refs=[{**x,"destino":"inicio"},{**y,"destino":"final"}]
            def plan(action,**args):return c.post(root+"plano_referencias",json={"acao":action,**args})
            self.assertEqual(plan("salvar",referencias=refs,contexto=False).status_code,200)
            self.assertEqual(plan("validar",referencias=refs,duracao=4).status_code,200)
            self.assertEqual(plan("validar",referencias=refs,duracao=1).status_code,400)
            c=app()
            restored=plan("abrir").json
            self.assertFalse(restored["contexto"])
            self.assertEqual([p["id"] for p in restored["referencias"]],[x["id"],y["id"]])
            updated=[{**y,"destino":"intervalo","de":2,"ate":3},{**x,"destino":"inicio"}]
            self.assertEqual(plan("salvar",referencias=updated,contexto=True).status_code,200)
            self.assertEqual(plan("validar",referencias=updated,duracao=4).status_code,200)
            self.assertEqual(plan("validar",referencias=updated,duracao=2).status_code,400)
            self.assertEqual(plan("abrir").json["referencias"][0]["id"],y["id"])
            (base/"editor_referencias"/(x["id"]+".wav")).unlink()
            result=plan("abrir").json
            self.assertEqual(len(result["referencias"]),1)
            self.assertEqual(len(result["avisos"]),1)
            self.assertEqual(plan("salvar",referencias=updated).status_code,400)
    def test_guia_editavel_gera_nova_versao_sem_alterar_original(self):
        import json
        import numpy as np
        from flask import Flask, jsonify
        from editor_musical import registrar, validar_notas
        from midi_orfeu import escrever_midi
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);rd=base/"editor_referencias";rd.mkdir();ident="a"*32
            tone(rd/(ident+".wav"),440,seconds=2)
            tone(rd/(ident+"_guia.wav"),440,seconds=2)
            notes=[[0,1,69,100,0],[1,2,72,100,0]]
            escrever_midi(str(rd/(ident+".mid")),notes,120)
            meta={"tipo":"melodia","modo":"notas","duracao":2,"pista":"vocals","inicio":0,"fim":2,"notas":2,"audio":ident+".wav","guia":ident+"_guia.wav","eventos_notas":notes}
            (rd/(ident+".json")).write_text(json.dumps(meta))
            a=Flask(__name__)
            registrar(a,lambda u:"",base,imageio_ffmpeg.get_ffmpeg_exe,lambda _:{"faixas":[]},lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None)
            c=a.test_client();root="/api/editor_musical/notas_referencia"
            opened=c.post(root,json={"id":ident})
            self.assertEqual(opened.json["notas"],notes)
            changed=[[0,1,81,100,0],[1,2,84,100,0]]
            pre=c.post(root,json={"id":ident,"acao":"preescutar","notas":changed})
            self.assertEqual(pre.status_code,200,pre.json)
            pcm=_pcm(imageio_ffmpeg.get_ffmpeg_exe(),base/pre.json["url"].removeprefix("/gerados/"),44100)
            segment=pcm[4410:39690,0]
            self.assertAlmostEqual(np.argmax(np.abs(np.fft.rfft(segment)))*44100/len(segment),880,delta=3)
            saved=c.post(root,json={"id":ident,"acao":"salvar","notas":changed,"destino":"final"})
            self.assertEqual(saved.status_code,200,saved.json)
            new=saved.json["id"]
            self.assertNotEqual(new,ident)
            self.assertEqual(saved.json["destino"],"final")
            self.assertEqual(c.post(root,json={"id":ident}).json["notas"],notes)
            self.assertEqual(c.post(root,json={"id":new}).json["notas"],changed)
            self.assertTrue((rd/(new+".mid")).is_file())
            self.assertEqual(c.post(root,json={"id":ident,"acao":"salvar","notas":[[0,3,69,100,0]]}).status_code,400)
            with self.assertRaises(ValueError):validar_notas([[0,1,128,100,0]],2)
    def test_acordes_espectrais_e_silencio(self):
        import numpy as np
        from midi_orfeu import notas_polifonicas
        sr=22050;t=np.arange(sr)/sr
        chord=lambda ns:sum(.13*np.sin(2*np.pi*440*2**((n-69)/12)*t)+.025*np.sin(4*np.pi*440*2**((n-69)/12)*t) for n in ns)
        y=np.concatenate((np.zeros(sr//2),chord([60,64,67]),chord([62,65,69]),np.zeros(sr//2)))
        notes=notas_polifonicas(y,sr)
        at=lambda when:{n for a,b,n,v,ch in notes if a<when<b}
        self.assertEqual(at(1),{60,64,67},notes)
        self.assertEqual(at(2),{62,65,69},notes)
        self.assertFalse(at(.2));self.assertFalse(at(2.8))
        self.assertEqual(notas_polifonicas(np.zeros(sr),sr),[])
    def test_notas_simultaneas_e_colisao_midi(self):
        from editor_musical import validar_notas
        self.assertEqual(len(validar_notas([[0,1,60,100,0],[0,1,64,100,0]],2)),2)
        with self.assertRaises(ValueError):validar_notas([[0,1,60,100,0],[.5,1.5,60,100,0]],2)
    def test_encaixe_de_guia_preserva_altura_e_limites(self):
        import numpy as np
        from editor_musical import preparar_guia
        sr=8000;notes=[[0,.5,69,100,0],[.5,1,72,100,0]]
        guide=sintetizar_notas(notes,1,sr)
        one=preparar_guia(guide,notes,1,2,"uma",0,sr)
        self.assertTrue(np.all(one[sr:]==0))
        loop=preparar_guia(guide,notes,1,2,"repetir",0,sr)
        np.testing.assert_array_equal(loop[:sr],loop[sr:])
        fit=preparar_guia(guide,notes,1,2,"adaptar",-6,sr)
        self.assertEqual(len(fit),2*sr)
        x=fit[800:7200,0]
        self.assertAlmostEqual(np.argmax(np.abs(np.fft.rfft(x)))*sr/len(x),440,delta=3)
        y=fit[8800:15200,0]
        self.assertAlmostEqual(np.argmax(np.abs(np.fft.rfft(y)))*sr/len(y),523.25,delta=3)
        original=np.zeros((4*sr,2),np.float32)
        final=camada_guia(original,fit,1,3,sr)
        self.assertTrue(np.array_equal(final[:sr],original[:sr]))
        self.assertTrue(np.array_equal(final[3*sr:],original[3*sr:]))
        with self.assertRaises(ValueError):preparar_guia(guide,notes,1,10,"adaptar",0,sr)
    def test_arranjo_previa_igual_a_montagem_final_sem_ia(self):
        import json
        import numpy as np
        from flask import Flask, jsonify
        from editor_musical import registrar, _write_pcm
        from midi_orfeu import escrever_midi
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);rd=base/"editor_referencias";rd.mkdir()
            ff=imageio_ffmpeg.get_ffmpeg_exe();sr=44100
            _write_pcm(ff,base/"mix.wav",np.zeros((4*sr,2),np.float32),sr)
            refs=[]
            for i,n in enumerate((69,72)):
                ident=str(i+1)*32;notes=[[0,1,n,100,0]]
                guide=sintetizar_notas(notes,1,sr)
                _write_pcm(ff,rd/(ident+".wav"),guide,sr);_write_pcm(ff,rd/(ident+"_guia.wav"),guide,sr)
                escrever_midi(str(rd/(ident+".mid")),notes,120)
                meta={"tipo":"melodia","modo":"notas","duracao":1,"pista":"piano","inicio":0,"fim":1,"notas":1,"audio":ident+".wav","guia":ident+"_guia.wav","eventos_notas":notes}
                (rd/(ident+".json")).write_text(json.dumps(meta))
                refs.append({"id":ident,"destino":"intervalo","de":i*2,"ate":i*2+1.5,"encaixe":"adaptar","ganho_db":-6})
            def resolve(u):
                p=base/u.removeprefix("/gerados/")
                return str(p) if p.is_file() else ""
            a=Flask(__name__)
            registrar(a,resolve,base,lambda:ff,lambda _:{"faixas":[]},lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None)
            c=a.test_client();root="/api/editor_musical/"
            pre=c.post(root+"arranjo_referencias",json={"referencias":refs,"duracao":4})
            self.assertEqual(pre.status_code,200,pre.json)
            self.assertEqual(pre.json["guias"],2)
            self.assertEqual(pre.json["regioes"][1]["inicio"],2)
            final=c.post(root+"aplicar_referencias",json={"referencias":refs,"url":"/gerados/mix.wav"})
            self.assertEqual(final.status_code,200,final.json)
            preview=_pcm(ff,resolve(pre.json["url"]),sr);rendered=_pcm(ff,resolve(final.json["url"]),sr)
            np.testing.assert_array_equal(preview,rendered)
            self.assertTrue(np.all(preview[round(1.5*sr):2*sr]==0))
            self.assertEqual(c.post(root+"arranjo_referencias",json={"referencias":refs,"duracao":2}).status_code,400)
    def test_guia_ritmica_ataques_sem_copiar_audio(self):
        import numpy as np
        from midi_orfeu import extrair_pulsos,sintetizar_pulsos
        sr=22050;duration=2;source=np.zeros(sr*duration,np.float32)
        for at in (.2,.7,1.3):
            start=round(at*sr);x=np.arange(round(.09*sr))/sr
            source[start:start+len(x)]=.5*np.sin(2*np.pi*440*x)*np.exp(-x/.025)
        pulses=extrair_pulsos(source,sr)
        self.assertEqual(len(pulses),3,pulses)
        for (detected,v),expected in zip(pulses,(.2,.7,1.3)):self.assertAlmostEqual(detected,expected,delta=.03)
        guide=sintetizar_pulsos(pulses,duration,sr)
        self.assertEqual(guide.shape,(sr*2,2))
        self.assertTrue(np.all(guide[:round(.15*sr)]==0))
        self.assertFalse(np.array_equal(guide[:,0],source))
        self.assertEqual(extrair_pulsos(np.zeros(sr),sr),[])
    def test_contexto_ritmico_usa_guia_e_nao_gravacao(self):
        import numpy as np
        from flask import Flask,jsonify
        from editor_musical import registrar,_write_pcm
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);ff=imageio_ffmpeg.get_ffmpeg_exe();sr=44100
            tone(base/"mix.wav",440,seconds=2)
            def resolve(u):
                p=base/u.removeprefix("/gerados/")
                return str(p) if p.is_file() else ""
            a=Flask(__name__)
            registrar(a,resolve,base,lambda:ff,lambda _:{"faixas":[]},lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None)
            c=a.test_client();root="/api/editor_musical/"
            ref=c.post(root+"referencia",json={"url":"/gerados/mix.wav","inicio":0,"fim":1,"tipo":"ritmo","modo":"inspirar"})
            self.assertEqual(ref.status_code,200,ref.json)
            self.assertGreaterEqual(ref.json["pulsos"],1)
            self.assertTrue(resolve(ref.json["midi"]))
            context=c.post(root+"contexto_referencias",json={"referencias":[{"id":ref.json["id"]}]})
            self.assertEqual(context.status_code,200,context.json)
            guide=_pcm(ff,resolve(ref.json["guia"]),sr);rendered=_pcm(ff,resolve(context.json["url"]),sr)
            np.testing.assert_array_equal(guide,rendered)
            self.assertFalse(np.array_equal(guide,_pcm(ff,resolve(ref.json["url"]),sr)))
    def test_editar_ritmo_fixo_e_sobrepor_melodia(self):
        import json
        import numpy as np
        from flask import Flask,jsonify
        from editor_musical import registrar,_write_pcm
        from midi_orfeu import escrever_midi
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);ff=imageio_ffmpeg.get_ffmpeg_exe();sr=44100
            tone(base/"source.wav",440,seconds=2)
            _write_pcm(ff,base/"mix.wav",np.zeros((2*sr,2),np.float32),sr)
            def resolve(u):
                p=base/u.removeprefix("/gerados/")
                return str(p) if p.is_file() else ""
            a=Flask(__name__)
            registrar(a,resolve,base,lambda:ff,lambda _:{"faixas":[]},lambda _:jsonify(erro="Sem IA"),lambda *a,**k:None)
            c=a.test_client();root="/api/editor_musical/"
            r=c.post(root+"referencia",json={"url":"/gerados/source.wav","inicio":0,"fim":1,"tipo":"ritmo","modo":"notas"})
            self.assertEqual(r.status_code,200,r.json)
            ident=r.json["id"];old=c.post(root+"pulsos_referencia",json={"id":ident}).json["pulsos"]
            edited=[[.1,100,"bumbo"],[.1,75,"chimbal"],[.6,80,"caixa"]]
            payload={"id":ident,"pulsos":edited,"destino":"toda","encaixe":"adaptar","ganho_db":-6,"timbre":"bumbo","bpm":96}
            preview=c.post(root+"pulsos_referencia",json={**payload,"acao":"preescutar"})
            self.assertEqual(preview.status_code,200,preview.json)
            saved=c.post(root+"pulsos_referencia",json={**payload,"acao":"salvar"})
            self.assertEqual(saved.status_code,200,saved.json)
            self.assertNotEqual(saved.json["id"],ident)
            self.assertEqual(saved.json["timbre"],"bumbo")
            self.assertEqual(saved.json["bpm"],96)
            import zipfile
            tracks=c.post(root+"pulsos_referencia",json={**payload,"acao":"pistas"})
            self.assertEqual(tracks.status_code,200,tracks.json)
            self.assertEqual({x["instrumento"] for x in tracks.json["pistas"]},{"bumbo","caixa","chimbal"})
            with zipfile.ZipFile(resolve(tracks.json["zip"])) as z:self.assertEqual(set(z.namelist()),{"bumbo.wav","caixa.wav","chimbal.wav"})
            solo=c.post(root+"pulsos_referencia",json={**payload,"acao":"preescutar","instrumento":"chimbal"})
            self.assertEqual(solo.status_code,200,solo.json)
            self.assertEqual(solo.json["pulsos"],1)
            ch=next(x for x in tracks.json["pistas"] if x["instrumento"]=="chimbal")
            np.testing.assert_array_equal(_pcm(ff,resolve(solo.json["url"]),sr),_pcm(ff,resolve(ch["url"]),sr))
            mixed=sum(_pcm(ff,resolve(x["url"]),sr) for x in tracks.json["pistas"])
            np.testing.assert_allclose(mixed,_pcm(ff,resolve(saved.json["guia"]),sr),atol=1e-7,rtol=1e-6)
            self.assertEqual(saved.json["instrumentos_ritmo"],["bumbo","caixa","chimbal"])
            midi=Path(resolve(saved.json["midi"])).read_bytes()
            self.assertIn(b"\xff\x51\x03"+int(60e6/96).to_bytes(3,"big"),midi)
            aligned=c.post(root+"pulsos_referencia",json={**payload,"acao":"alinhar","divisao":2,"swing":66,"forca":0})
            self.assertEqual(aligned.status_code,200,aligned.json)
            self.assertEqual(aligned.json["pulsos"],edited)
            for key in (36,38,42):self.assertIn(bytes([0x99,key]),midi)
            classified=c.post(root+"pulsos_referencia",json={"id":ident,"acao":"classificar"})
            self.assertEqual(classified.status_code,200,classified.json)
            self.assertTrue(all(len(e)==3 for e in classified.json["pulsos"]))
            self.assertEqual(c.post(root+"pulsos_referencia",json={"id":ident}).json["pulsos"],old)
            self.assertEqual(c.post(root+"pulsos_referencia",json={"id":saved.json["id"]}).json["pulsos"],edited)
            self.assertEqual(c.post(root+"pulsos_referencia",json={**payload,"acao":"salvar","pulsos":[[.1,100],[.11,90]]}).status_code,400)
            rd=base/"editor_referencias";mid="b"*32;notes=[[0,1,69,100,0]]
            guide=sintetizar_notas(notes,1,sr)
            _write_pcm(ff,rd/(mid+".wav"),guide,sr);_write_pcm(ff,rd/(mid+"_guia.wav"),guide,sr)
            escrever_midi(str(rd/(mid+".mid")),notes,120)
            (rd/(mid+".json")).write_text(json.dumps({"tipo":"melodia","modo":"notas","duracao":1,"pista":"piano","inicio":0,"fim":1,"notas":1,"audio":mid+".wav","guia":mid+"_guia.wav","eventos_notas":notes}))
            refs=[saved.json,{"id":mid,"destino":"toda"}]
            arr=c.post(root+"arranjo_referencias",json={"referencias":refs,"duracao":2})
            self.assertEqual(arr.status_code,200,arr.json)
            final=c.post(root+"aplicar_referencias",json={"referencias":refs,"url":"/gerados/mix.wav"})
            self.assertEqual(final.status_code,200,final.json)
            np.testing.assert_array_equal(_pcm(ff,resolve(arr.json["url"]),sr),_pcm(ff,resolve(final.json["url"]),sr))
            self.assertEqual(arr.json["guias"],2)
    def test_timbres_percussivos_distintos_e_deterministicos(self):
        import numpy as np
        from midi_orfeu import sintetizar_pulsos,PERCUSSAO_MIDI
        pulses=[(.1,100),(.5,75)];sr=22050
        sounds={k:sintetizar_pulsos(pulses,1,sr,k) for k in PERCUSSAO_MIDI}
        self.assertEqual(set(PERCUSSAO_MIDI.values()),{36,37,38,42})
        for k,x in sounds.items():
            self.assertEqual(x.shape,(sr,2));self.assertTrue(np.isfinite(x).all())
            np.testing.assert_array_equal(x,sintetizar_pulsos(pulses,1,sr,k))
            self.assertTrue(np.all(x[:round(.1*sr)]==0))
        for k,x in sounds.items():
            for l,y in sounds.items():
                if k!=l:self.assertFalse(np.array_equal(x,y))
        with self.assertRaises(ValueError):sintetizar_pulsos(pulses,1,sr,"invalido")
    def test_kit_percussivo_simultaneo_e_classificacao(self):
        import numpy as np
        from midi_orfeu import sintetizar_pulsos,classificar_pulsos
        sr=22050
        events=[[.1,100,"bumbo"],[.1,75,"chimbal"],[.6,90,"caixa"]]
        mixed=sintetizar_pulsos(events,1,sr)
        expected=sum(sintetizar_pulsos([e],1,sr) for e in events)
        np.testing.assert_array_equal(mixed,expected)
        source=np.zeros(sr,np.float32)
        for at,hz in ((.1,75),(.4,700),(.7,5500)):
            x=np.arange(round(.085*sr))/sr
            i=round(at*sr);source[i:i+len(x)]=.5*np.sin(2*np.pi*hz*x)*np.exp(-x/.025)
        self.assertEqual([e[2] for e in classificar_pulsos(source,sr,[[.1,100],[.4,100],[.7,100]])],["bumbo","caixa","chimbal"])
    def test_andamento_e_swing_preservam_instrumentos(self):
        from midi_orfeu import estimar_andamento,alinhar_pulsos
        events=[[i*.5,100,"bumbo"] for i in range(8)]
        result=estimar_andamento(events)
        self.assertEqual(result["bpm"],120)
        self.assertEqual(result["alternativas"],[60,240])
        self.assertIsNone(estimar_andamento(events[:2])["bpm"])
        off=[[.245,80,"chimbal"],[.51,100,"bumbo"],[.245,90,"caixa"]]
        swung=alinhar_pulsos(off,2,120,2,66,100)
        self.assertAlmostEqual(swung[0][0],.33)
        self.assertAlmostEqual(swung[1][0],.5)
        self.assertEqual([x[1:] for x in swung],[x[1:] for x in off])
        self.assertEqual(alinhar_pulsos(off,2,120,2,66,0),off)
        with self.assertRaises(ValueError):alinhar_pulsos(off,2,120,2,90,100)
if __name__=="__main__":unittest.main()
