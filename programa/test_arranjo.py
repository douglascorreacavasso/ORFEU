import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from arranjo import Projetos, fonte, validar, renderizar, registrar, Conflito


class TestArranjo(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name);self.ff=imageio_ffmpeg.get_ffmpeg_exe()
        self.x=np.full(48000,.2,dtype=np.float32)
        sf.write(self.out/"a.wav",self.x,48000,subtype="FLOAT")
        sf.write(self.out/"b.wav",np.column_stack((self.x*2,self.x*.5)),48000,subtype="FLOAT")
        self.p={"titulo":"Teste","pistas":[{"id":"a","nome":"A"},{"id":"b","nome":"B"}],
                "clips":[self.clip("a",0,500),self.clip("b",250,500)]}

    def clip(self,id,start,duration):
        f=fonte(self.out,"/gerados/"+id+".wav")
        return {"id":id,"pista":id,"url":f["url"],"identidade":f["identidade"],
                "inicio_ms":start,"recorte_ms":100,"duracao_ms":duration}

    def test_render_overlap(self):
        before=(self.out/"a.wav").read_bytes()
        r=renderizar(self.ff,self.out,self.p,self.out/"mix.wav")
        y,sr=sf.read(self.out/"mix.wav",dtype="float32")
        self.assertEqual((sr,len(y)),(48000,36000))
        np.testing.assert_allclose(y[100], [.2,.2],atol=1e-6)
        np.testing.assert_allclose(y[14000],[.6,.3],atol=1e-6)
        np.testing.assert_allclose(y[-1],[.4,.1],atol=1e-6)
        self.assertEqual(r["clips_renderizados"],2)
        self.assertEqual(before,(self.out/"a.wav").read_bytes())

    def test_fade_mute_solo_gain(self):
        self.p["pistas"][0].update(solo=True,balanco=-1,ganho_db=-6)
        self.p["clips"][0].update(fade_in_ms=20,fade_out_ms=20)
        r=renderizar(self.ff,self.out,self.p,self.out/"mix.wav")
        y,_=sf.read(self.out/"mix.wav")
        self.assertEqual(r["clips_renderizados"],1)
        self.assertEqual(y[0,0],0)
        self.assertAlmostEqual(y[1000,0],.2*10**(-6/20),places=6)
        self.assertTrue(np.all(y[:,1]==0))
        self.assertTrue(np.all(y[24000:]==0))

    def test_persistencia_e_conflito(self):
        a=Projetos(self.out).salvar(self.p)
        self.p["titulo"]="Outra"
        b=Projetos(self.out).salvar(self.p,a["id"],a["rev"])
        self.assertEqual(b["rev"],2)
        self.assertEqual(b["historico"][0]["projeto"]["titulo"],"Teste")
        self.assertEqual(Projetos(self.out).abrir(a["id"]),b)
        with self.assertRaises(Conflito):Projetos(self.out).salvar(self.p,a["id"],1)
        self.assertEqual(Projetos(self.out).listar()[0]["titulo"],"Outra")

    def test_fonte_alterada_e_validacao(self):
        self.p["clips"][0]["inicio_ms"]=-1
        with self.assertRaises(ValueError):validar(self.out,self.p)
        self.p["clips"][0]["inicio_ms"]=0
        self.p["clips"][0]["url"]="/gerados/../a.wav"
        with self.assertRaises(ValueError):validar(self.out,self.p)
        self.p["clips"][0]["url"]="/gerados/a.wav"
        sf.write(self.out/"a.wav",self.x[:1000],48000,subtype="FLOAT")
        with self.assertRaises(ValueError):renderizar(self.ff,self.out,self.p,self.out/"mix.wav")
        self.assertFalse((self.out/"mix.wav").exists())

    def test_automacao_render_tempo_absoluto(self):
        self.p["clips"]=[self.p["clips"][0]]
        self.p["clips"][0].update(inicio_ms=250,duracao_ms=500,ganho_db=-6)
        self.p["pistas"][0].update(ganho_db=12,balanco=1,automacao={
            "ganho_db":[{"ms":0,"valor":-12},{"ms":500,"valor":0},{"ms":1000,"valor":12}],
            "balanco":[{"ms":250,"valor":-1},{"ms":750,"valor":1}]})
        renderizar(self.ff,self.out,self.p,self.out/"auto.wav")
        y,_=sf.read(self.out/"auto.wav")
        self.assertTrue(np.all(y[:12000]==0))
        for frame in (12000,18000,24000,35999):
            t=frame/48;db=-12+24*t/1000;pan=-1+2*(t-250)/500
            amp=.2*10**((db-6)/20)
            np.testing.assert_allclose(y[frame],[amp*min(1,1-pan),amp*min(1,1+pan)],atol=2e-7)

    def test_automacao_persistencia_e_validacao(self):
        points=[{"ms":10,"valor":-3},{"ms":1500,"valor":-1}]
        self.p["pistas"][0]["automacao"]={"ganho_db":points}
        a=Projetos(self.out).salvar(self.p)
        b=Projetos(self.out).abrir(a["id"])
        self.assertEqual(b["projeto"]["pistas"][0]["automacao"]["ganho_db"],points)
        for bad in ({"balanco":[{"ms":0,"valor":2}]},{"ganho_db":[{"ms":5,"valor":1},{"ms":5,"valor":0}]},
                    {"ganho_db":[{"ms":-1,"valor":0}]},{"frequencia":[]},{"ganho_db":[{"ms":1,"valor":float("nan")}]},
                    {"ganho_db":[{"ms":i,"valor":0} for i in range(257)]}):
            self.p["pistas"][0]["automacao"]=bad
            with self.assertRaises(ValueError):validar(self.out,self.p)

    def test_automacao_constante_e_fader_legado(self):
        self.p["pistas"][0]["automacao"]={"ganho_db":[{"ms":150,"valor":-6}]}
        self.p["clips"]=[self.p["clips"][0]]
        renderizar(self.ff,self.out,self.p,self.out/"constant.wav")
        y,_=sf.read(self.out/"constant.wav")
        np.testing.assert_allclose(y,.2*10**(-6/20),atol=2e-7)
        self.p["pistas"][0]["automacao"]={}
        self.p["pistas"][0]["ganho_db"]=-6
        renderizar(self.ff,self.out,self.p,self.out/"legacy.wav")
        z,_=sf.read(self.out/"legacy.wav")
        np.testing.assert_allclose(z,y,atol=2e-7)

    def test_warp_pitch_duracao_segmentos(self):
        from warp_musical import aplicar
        sr=48000;t=np.arange(sr*2)/sr
        x=np.column_stack((.2*np.sin(2*np.pi*440*t),.1*np.sin(2*np.pi*660*t))).astype("float32")
        pts=[{"fonte_ms":0,"destino_ms":0},{"fonte_ms":1000,"destino_ms":1500},{"fonte_ms":2000,"destino_ms":2500}]
        y=aplicar(self.ff,x,pts,2500)
        self.assertEqual(y.shape,(120000,2))
        np.testing.assert_array_equal(y[72000:],x[48000:])
        for i,target in enumerate((440,660)):
            z=y[4800:67200,i];freq=np.argmax(np.abs(np.fft.rfft(z*np.hanning(len(z)))))*sr/len(z)
            self.assertLess(abs(freq-target),2)
        for n in (500,750,1000,1500,2000):
            z=aplicar(self.ff,x[:sr],[{"fonte_ms":0,"destino_ms":0},{"fonte_ms":1000,"destino_ms":n}],n)
            self.assertEqual(len(z),n*48)

    def test_warp_render_persistencia(self):
        sr=48000;t=np.arange(sr*2)/sr
        sf.write(self.out/"a.wav",.2*np.sin(2*np.pi*440*t),sr,subtype="FLOAT")
        c=self.clip("a",200,1250);c["recorte_ms"]=0
        c["warp"]=[{"fonte_ms":0,"destino_ms":0},{"fonte_ms":1000,"destino_ms":1250}]
        self.p["clips"]=[c]
        before=(self.out/"a.wav").read_bytes()
        a=Projetos(self.out).salvar(self.p)
        p=Projetos(self.out).abrir(a["id"])["projeto"]
        self.assertEqual(p["clips"][0]["warp"],c["warp"])
        r=renderizar(self.ff,self.out,p,self.out/"warp.wav")
        self.assertEqual(r["clips_warp"],1)
        y,_=sf.read(self.out/"warp.wav")
        self.assertEqual(len(y),1450*48)
        self.assertTrue(np.all(y[:9600]==0))
        self.assertGreater(np.max(np.abs(y[9600:])),.1)
        self.assertEqual(before,(self.out/"a.wav").read_bytes())

    def test_warp_invalidos(self):
        from warp_musical import validar_warp
        for a,b in ((0,500),(100,500),(1000,100),(100,150)):
            with self.assertRaises(ValueError):
                validar_warp([{"fonte_ms":0,"destino_ms":0},{"fonte_ms":a,"destino_ms":b}],b)
        c=self.p["clips"][0]
        c["warp"]=[{"fonte_ms":0,"destino_ms":0},{"fonte_ms":1000,"destino_ms":500}]
        with self.assertRaises(ValueError):renderizar(self.ff,self.out,self.p,self.out/"invalid.wav")
        self.assertFalse((self.out/"invalid.wav").exists())

    def test_fx_bus_routing_gain_and_bypass(self):
        self.p["buses"]=[{"id":"bus1","nome":"Grupo","ganho_db":-6}]
        self.p["pistas"][0].update(bus="bus1",fx=[{"tipo":"eq","ativo":False,"params":{"db":12}}])
        renderizar(self.ff,self.out,self.p,self.out/"bus.wav")
        y,_=sf.read(self.out/"bus.wav")
        g=10**(-6/20)
        np.testing.assert_allclose(y[100],[.2*g,.2*g],atol=1e-6)
        np.testing.assert_allclose(y[14000],[.4+.2*g,.1+.2*g],atol=1e-6)
        a=Projetos(self.out).salvar(self.p)
        self.assertEqual(a["projeto"]["pistas"][0]["bus"],"bus1")
        self.assertFalse(a["projeto"]["pistas"][0]["fx"][0]["ativo"])

    def test_fx_sidechain_and_delay(self):
        self.p["pistas"][0]["fx"]=[{"tipo":"compressor","chave":"b","params":{"threshold_db":-30,"ratio":10,"attack_ms":1,"release_ms":50}}]
        renderizar(self.ff,self.out,self.p,self.out/"duck.wav")
        y,_=sf.read(self.out/"duck.wav")
        self.assertAlmostEqual(y[6000,0],.2,places=5)
        self.assertLess(y[21000,0]-.4,.08)
        self.p["pistas"][1]["mudo"]=True
        renderizar(self.ff,self.out,self.p,self.out/"key_muted.wav")
        z,_=sf.read(self.out/"key_muted.wav")
        self.assertAlmostEqual(z[21000,0],.2,places=5)
        self.p["pistas"][0]["fx"]=[{"tipo":"delay","params":{"ms":100,"feedback":0,"mix":1}}]
        self.p["clips"]=self.p["clips"][:1];self.p["tail_ms"]=200
        renderizar(self.ff,self.out,self.p,self.out/"delay.wav")
        z,_=sf.read(self.out/"delay.wav")
        self.assertEqual(len(z),33600)
        self.assertTrue(np.all(z[:4800]==0))
        np.testing.assert_allclose(z[4800:28800],.2,atol=1e-6)
        self.assertTrue(np.all(z[28800:]==0))

    def test_fx_rejeita_roteamento_invalido(self):
        self.p["pistas"][0]["bus"]="inexistente"
        with self.assertRaises(ValueError):validar(self.out,self.p)
        self.p["pistas"][0]["bus"]=""
        for e in ({"tipo":"compressor","chave":"a"},{"tipo":"compressor","chave":"x"},{"tipo":"eq","params":{"q":0}},
                  {"tipo":"delay","params":{"feedback":1}},{"tipo":"inexistente"}):
            self.p["pistas"][0]["fx"]=[e]
            with self.assertRaises(ValueError):validar(self.out,self.p)

    def test_fx_dsp(self):
        import efeitos_arranjo as fx
        sr=48000;t=np.arange(sr)/sr
        x=np.column_stack((.2*np.sin(2*np.pi*1000*t),.2*np.sin(2*np.pi*1000*t))).astype("float32")
        y=fx.cadeia(x.copy(),fx.validar_cadeia([{"tipo":"eq","params":{"hz":1000,"db":6}}],set()))
        self.assertAlmostEqual(float(np.std(y[10000:])/np.std(x[10000:])),10**(6/20),places=2)
        z=fx.cadeia(x.copy()*10,fx.validar_cadeia([{"tipo":"limiter","params":{"ceiling_db":-6}}],set()))
        self.assertLessEqual(float(np.max(np.abs(z))),10**(-6/20)+1e-6)
        for t in ("gate","deesser","reverb"):
            y=fx.cadeia(x.copy(),fx.validar_cadeia([{"tipo":t}],set()))
            self.assertEqual(y.shape,x.shape)
            self.assertTrue(np.isfinite(y).all())

    def test_api(self):
        from flask import Flask
        app=Flask(__name__);saved=[]
        registrar(app,self.out,lambda:self.ff,lambda *a,**k:saved.append(a))
        c=app.test_client()
        a=c.post("/api/arranjo/salvar",json={"projeto":self.p}).json
        self.assertEqual(c.get("/api/arranjo/projetos/"+a["id"]).json["rev"],1)
        self.assertEqual(c.post("/api/arranjo/salvar",json={"id":a["id"],"rev":0,"projeto":self.p}).status_code,409)
        r=c.post("/api/arranjo/render",json={"projeto":self.p,"biblioteca":True})
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(len(saved),1)
        self.assertEqual(c.post("/api/arranjo/fonte",json={"url":"/gerados/../a.wav"}).status_code,422)


if __name__=="__main__":unittest.main()
