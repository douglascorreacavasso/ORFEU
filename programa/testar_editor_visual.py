"""Teste visual com pistas PCM sintéticas e legendas fixas. Não executa IA."""
import math, struct, wave, tempfile, threading, os
from pathlib import Path
from flask import Flask, send_from_directory, jsonify, request
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
import imageio_ffmpeg
from editor_musical import registrar

def main():
    with tempfile.TemporaryDirectory() as d:
        base=Path(d); sr=8000; dur=16
        names=["vocals","drums","bass","guitar","piano","other"]; arr=[]
        for k,n in enumerate(names):
            data=[int(2700*(.2+.8*math.sin(math.pi*i/sr*(k+1)/4)**2)*math.sin(2*math.pi*[310,75,110,440,660,880][k]*i/sr)) for i in range(sr*dur)]
            if n=="piano":
                data=[int(sum(850*math.sin(2*math.pi*440*2**((note-69)/12)*i/sr) for note in (60,64,67))) for i in range(sr*dur)]
            arr.append(data)
            with wave.open(str(base/(n+".wav")),"wb") as f:
                f.setparams((1,2,sr,0,"NONE","not compressed")); f.writeframes(struct.pack("<"+"h"*len(data),*data))
        mix=[sum(v) for v in zip(*arr)]
        with wave.open(str(base/"mix.wav"),"wb") as f:
            f.setparams((1,2,sr,0,"NONE","not compressed"));f.writeframes(struct.pack("<"+"h"*len(mix),*mix))
        app=Flask(__name__,static_folder=None); web=Path(__file__).resolve().parent/"web"
        @app.get("/")
        def index():return send_from_directory(web,"index.html")
        @app.get("/web/<path:p>")
        def assets(p):return send_from_directory(web,p)
        @app.get("/gerados/<path:p>")
        def audio(p):return send_from_directory(base,p)
        @app.get("/api/picos")
        def peaks():
            return jsonify(duracao=dur,picos=[max(abs(x) for x in mix[i:i+400])/10000 for i in range(0,len(mix),400)])
        @app.get("/api/biblioteca")
        def bib():return jsonify(sons=[{"nome":"Faixa de teste · tons sintéticos","url":"/gerados/mix.wav","tipo":"musica","tags":["Synthwave","Piano"]}])
        def resolve(u):
            if not isinstance(u,str) or not u.startswith("/gerados/"):return ""
            p=(base/u[len("/gerados/"):]).resolve()
            return str(p) if p.is_file() and p.is_relative_to(base) else ""
        def repaint(data):
            assert data["inicio"]<data["fim"] and data["versoes"]==2 and "mais suave" in data["estilo"]
            return jsonify(erro="ACE-Step não instalado neste teste."),503
        registrar(app,resolve,base,imageio_ffmpeg.get_ffmpeg_exe,
                  lambda u:{"faixas":[{"nome":n,"url":"/gerados/"+n+".wav"} for n in names]},
                  repaint,lambda *a,**k:None,
                  transcrever=lambda _: [{"start":1,"end":4,"text":"[Teste] A luz da manhã"},{"start":5,"end":8,"text":"[Teste] O céu vai brilhar"},{"start":9,"end":13,"text":"[Teste] Eu sigo a canção"}])
        server=make_server("127.0.0.1",0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            dest=Path("prints_reais");dest.mkdir(exist_ok=True)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(**({"executable_path":os.environ["ORFEU_CHROMIUM"]} if os.environ.get("ORFEU_CHROMIUM") else {}))
                page=browser.new_page(viewport={"width":1920,"height":1080})
                page.add_init_script("localStorage.setItem('orfeu_tour_off','1')")
                page.goto("http://127.0.0.1:"+str(server.server_port))
                page.evaluate("window.OFTelas.tecnica('compositor')")
                page.locator('[data-r5-comp-tab="estilos"]').click()
                page.locator('#r5-comp-styles summary').filter(has_text="Prompt e sugestões completas").click()
                page.locator("#cmp-style").fill("Synthwave")
                page.locator("#cmp-styles-list button").filter(has_text="+ Piano").click()
                page.locator("#cmp-styles-list button").filter(has_text="+ Voz feminina").click()
                assert page.locator("#cmp-style").input_value()=="Synthwave, Piano, Voz feminina"
                page.locator("#cmp-styles-list button").filter(has_text="+ Piano").click()
                assert page.locator("#cmp-style").input_value()=="Synthwave, Voz feminina"
                page.locator('[data-r5-comp-tab="letra"]').click()
                page.locator("#cmp-letra").fill("[Verso]\nA luz da manhã\nO céu vai brilhar\n\n[Refrão]\nEu sigo a canção")
                page.locator('[data-r5-comp-tab="versoes"]').click()
                page.locator("#cmp-historico [data-open-editor]").click()
                page.wait_for_function("document.querySelectorAll('#oe-tracks canvas').length===7 && !document.querySelector('#oe-project-save').disabled")
                assert page.locator("#oe-apply").is_disabled()
                page.locator("#oe-tracks .orf-lyric").nth(1).click()
                assert page.locator("#oe-context").inner_text()=="Voz"
                assert page.locator("#oe-lyrics").input_value()=="[Teste] O céu vai brilhar"
                assert page.locator("[data-effect=deesser]").is_enabled()
                page.locator("#oe-start").fill("5");page.locator("#oe-start").dispatch_event("change")
                page.locator("#oe-end").fill("8");page.locator("#oe-end").dispatch_event("change")
                page.locator("#oe-use-lyrics").click()
                assert page.locator("#oe-start").input_value()=="5.00"
                assert page.locator("#oe-end").input_value()=="8.00"
                assert page.locator("#oe-lyrics").input_value()=="[Teste] O céu vai brilhar"
                page.locator("#oe-prompt").fill("Deixe a bateria mais suave, mantendo a melodia.")
                page.locator("[data-effect=gain]").click()
                page.locator("#oe-gain-apply").click()
                page.wait_for_function("document.querySelector('#oe-status').textContent.includes('Versões prontas')")
                assert list(base.glob("edicao_*.wav"))
                page.locator("#oe-lyrics").fill("O céu vai se iluminar")
                page.locator("#oe-apply").click()
                page.wait_for_function("document.querySelector('#oe-status').textContent.includes('ACE-Step não instalado')")
                page.locator("#oe-tracks .orf-lyric").nth(1).click()
                page.locator("#oe-lyrics").fill("O céu vai se iluminar")
                page.locator("#oe-prompt").fill("Corrija a pronúncia e mantenha a melodia e o timbre.")
                page.locator("[data-effect=deesser]").click()
                page.locator("#oe-status").evaluate("(e)=>e.textContent='DEMONSTRAÇÃO DE TESTE: tons sintéticos e legendas de referência; sem inferência IA.'")
                page.evaluate("document.querySelector('#stage').scrollTop=0")
                page.wait_for_timeout(300)
                assert page.locator("#oe-gain-apply").is_visible()
                page.screenshot(path=str(dest/"16_editor_musical_teste.png"))
                assert page.locator('#oe-mark-preview').bounding_box()['y']+page.locator('#oe-mark-preview').bounding_box()['height'] <= 1000
                assert page.locator('#oe-chain-add').bounding_box()['y']+page.locator('#oe-chain-add').bounding_box()['height'] <= 1000
                page.screenshot(path=str(dest/"17_editor_contextual_voz_1920x1080.png"))
                page.locator(".orf-row[data-track=drums] .orf-label b").click()
                assert page.locator("#oe-context").inner_text()=="Bateria"
                assert page.locator("[data-effect=compress]").is_enabled()
                page.locator("[data-effect=compress]").click()
                page.locator("#oe-prompt").fill("Bateria mais suave, mantenha o ritmo.")
                page.screenshot(path=str(dest/"18_editor_contextual_bateria_1920x1080.png"))
                # Three independent edits, including overlapping time on different stems.
                def mark(track,a,b,effect):
                    page.locator("#oe-mark-new").click()
                    page.locator(".orf-row[data-track="+track+"] .orf-label b").last.click()
                    page.locator("#oe-start").fill(str(a));page.locator("#oe-start").dispatch_event("change")
                    page.locator("#oe-end").fill(str(b));page.locator("#oe-end").dispatch_event("change")
                    page.locator("[data-effect="+effect+"]").click()
                    page.locator("#oe-chain-add").click()
                    page.locator("#oe-mark-preview").click()
                    page.wait_for_function("!document.querySelector('#oe-mark-approve').disabled")
                    page.locator("#oe-mark-approve").click()
                mark("vocals",1,4,"deesser")
                mark("drums",5,8,"compress")
                mark("piano",6,6.8,"eq_high")
                assert page.locator("#oe-mark-total").inner_text()=="3/3 aprovadas"
                assert page.locator(".oe-marker").count()==3
                page.locator(".oe-marker[data-mark='2']").click()
                page.locator("#oe-mark-together").click()
                page.wait_for_function("document.querySelector('#oe-status').textContent.includes('Escuta conjunta · 2 ajustes')")
                assert list((base/"editor_patches").glob("conjunto_*.wav"))
                page.locator("#oe-stop").click()
                page.evaluate("window.ORFEditor.flush()")
                page.reload()
                page.evaluate("window.OFTelas.tecnica('compositor')")
                page.locator('[data-r5-comp-tab="versoes"]').click()
                page.locator("#cmp-historico [data-open-editor]").click()
                page.wait_for_function("document.querySelector('#oe-mark-total').textContent==='3/3 aprovadas' && !document.querySelector('#oe-mark-final').disabled")
                assert page.locator(".oe-marker").count()==3
                page.locator(".oe-marker[data-mark='3']").click()
                page.locator("#oe-prompt").fill("Teste de alteração posterior")
                assert page.locator("#oe-mark-final").is_disabled()
                assert page.locator("#oe-mark-total").inner_text()=="2/3 aprovadas"
                page.locator("#oe-prompt").fill("")
                page.locator("#oe-mark-preview").click()
                page.wait_for_function("!document.querySelector('#oe-mark-approve').disabled")
                page.locator("#oe-mark-approve").click()
                page.locator("#oe-mark-final").click()
                page.wait_for_function("document.querySelector('#oe-status').textContent.includes('Montagem pronta')")
                assert list(base.glob("montagem_*.wav"))
                page.locator("#oe-stop").click()
                page.locator(".oe-marker[data-mark='1']").click()
                page.locator("#oe-status").evaluate("(e)=>e.textContent='TESTE REAL: três efeitos locais em tons sintéticos; sem geração neural.'")
                page.evaluate("document.querySelector('#stage').scrollTop=0")
                assert page.locator("#oe-mark-final").bounding_box()["y"]<500
                page.screenshot(path=str(dest/"19_multimarcacoes_1920x1080.png"))
                page.screenshot(path=str(dest/"21_projeto_recuperado_1920x1080.png"))
                # Actual reference selection and crop, rhythm mode needs no external model.
                page.locator("#oe-back").click()
                page.locator('[data-r5-comp-tab="referencias"]').click()
                page.evaluate("window.ORFReferences.open({url:'/gerados/mix.wav',nome:'Referência de teste'})")
                # The visual fixture supplies a real peak response below.
                page.wait_for_function("!document.querySelector('#ref-add').disabled")
                page.locator("#r39-inline-reference .r39-ref-options summary").click()
                page.locator("#ref-separate").click()
                page.wait_for_function("document.querySelectorAll('#ref-track option').length===7")
                page.locator("#ref-track").select_option("vocals")
                page.wait_for_function("!document.querySelector('#ref-add').disabled && document.querySelector('#ref-status').textContent.includes('arraste')")
                page.locator("#ref-type").select_option("melodia")
                page.locator("#ref-mode").select_option("notas")
                page.locator("#ref-start").fill("2");page.locator("#ref-end").fill("4")
                page.locator("#ref-add").click()
                page.wait_for_function("document.querySelectorAll('.ref-plan').length===1")
                page.locator("#ref-track").select_option("piano")
                page.wait_for_function("!document.querySelector('#ref-add').disabled && document.querySelector('#ref-status').textContent.includes('arraste')")
                page.locator("#ref-method").select_option("poli")
                page.locator("#ref-start").fill("8");page.locator("#ref-end").fill("10")
                page.locator("#ref-dest").select_option("final")
                page.locator("#ref-mode").select_option("notas")
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/referencia") and r.request.method=="POST") as captured:
                    page.locator("#ref-add").click()
                poly=captured.value.json()
                assert poly.get("metodo")=="poli",poly
                poly_id=poly["id"]
                assert poly["pista"]=="piano" and poly["notas"]>=3,poly
                page.wait_for_function("document.querySelectorAll('.ref-plan').length===2")
                page.screenshot(path=str(dest/"20_referencias_dirigidas_1920x1080.png"))
                assert page.locator("#r39-inline-reference #ref-wave").is_visible()
                page.evaluate("window.ORFReferences.flush()")
                page.reload()
                page.evaluate("window.OFTelas.tecnica('compositor')")
                page.locator('[data-r5-comp-tab="referencias"]').click()
                page.wait_for_function("document.querySelectorAll('.ref-plan').length===2")
                refs=page.evaluate("window.ORFReferences.plans()")
                assert len(refs)==2
                page.locator(".ref-plan").first.get_by_text("Editar destino").click()
                page.locator("#ref-edit-dest").select_option("intervalo")
                page.locator("#ref-edit-de").fill("3");page.locator("#ref-edit-ate").fill("5")
                page.locator("#ref-fit").select_option("adaptar")
                page.locator("#ref-fit-gain").fill("-6")
                page.locator("#ref-fit-preview").click()
                page.wait_for_function("document.querySelector('#ref-edit-status').textContent.includes('Prévia pronta')")
                page.screenshot(path=str(dest/"25_encaixe_guia_1920x1080.png"))
                page.locator("#ref-edit-save").click()
                page.wait_for_function("!document.querySelector('#overlay').classList.contains('show')")
                changed=page.evaluate("window.ORFReferences.plans()")
                assert changed[0]["id"]==refs[0]["id"] and changed[0]["de"]==3 and changed[0]["encaixe"]=="adaptar" and changed[0]["ganho_db"]==-6
                page.locator(".ref-plan").first.get_by_title("Descer na sequência").click()
                page.evaluate("window.ORFReferences.flush()")
                refs=page.evaluate("window.ORFReferences.plans()")
                assert refs[1]["id"]==changed[0]["id"]
                page.evaluate("async ()=>await window.ORFReferences.validate(16)")
                page.evaluate("document.querySelector('#stage').scrollTop=0")
                page.screenshot(path=str(dest/"22_referencias_recuperadas_1920x1080.png"))
                poly_index=next(i for i,ref in enumerate(refs) if ref["id"]==poly_id)
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/notas_referencia")) as opened:
                    page.locator(".ref-plan").nth(poly_index).get_by_text("Editar melodia").click()
                events=opened.value.json()
                assert events.get("metodo")=="poli",events
                page.wait_for_function("document.querySelectorAll('.rn-note').length>0")
                assert page.locator(".rn-note").count()>=3
                assert "acordes estimados" in page.locator("#rn-title").inner_text().casefold(),page.locator("#rn-title").inner_text()
                pitch=int(page.locator("#rn-pitch").input_value())
                page.locator("#rn-quantize").click()
                page.locator("#rn-undo").click()
                assert int(page.locator("#rn-pitch").input_value())==pitch
                page.locator("#rn-octup").click()
                assert int(page.locator("#rn-pitch").input_value())==pitch+12
                page.locator("#rn-preview").click()
                page.wait_for_function("document.querySelector('#rn-status').textContent.includes('Pré-escuta pronta')")
                page.screenshot(path=str(dest/"23_editor_melodia_1920x1080.png"))
                page.screenshot(path=str(dest/"24_acordes_piano_roll_1920x1080.png"))
                page.locator("#rn-save").click()
                page.wait_for_function("!document.querySelector('#overlay').classList.contains('show')")
                newrefs=page.evaluate("window.ORFReferences.plans()")
                assert newrefs[poly_index]["id"]!=refs[poly_index]["id"] and newrefs[1-poly_index]["id"]==refs[1-poly_index]["id"]
                assert newrefs[1-poly_index]["encaixe"]=="adaptar"
                refs=newrefs
                page.locator("#cmp-dur").fill("16")
                page.locator("#cmp-ref-arrangement").click()
                page.wait_for_function("document.querySelectorAll('.ref-arr-band').length===2")
                assert page.locator("#ref-arr-audio").get_attribute("src")
                page.screenshot(path=str(dest/"26_arranjo_referencias_1920x1080.png"))
                page.locator("#modal .modal-f button").first.click()
                context=page.evaluate("async (refs)=>await API.post('/api/editor_musical/contexto_referencias',{referencias:refs})",refs)
                assert context["url"] and context["duracao"]>4
                result=page.evaluate("async (refs)=>await API.post('/api/editor_musical/aplicar_referencias',{url:'/gerados/mix.wav',referencias:refs})",refs)
                assert result["aplicadas"]==2 and list(base.glob("musica_referencias_*.wav"))
                page.evaluate("window.ORFReferences.open({url:'/gerados/mix.wav',nome:'Ritmo de teste'})")
                page.wait_for_function("document.querySelector('#ref-add') && !document.querySelector('#ref-add').disabled")
                page.locator("#r39-inline-reference .r39-ref-options summary").click()
                page.locator("#ref-type").select_option("ritmo")
                page.locator("#ref-mode").select_option("notas")
                page.locator("#ref-start").fill("0");page.locator("#ref-end").fill("2")
                page.locator("#ref-dest").select_option("toda")
                page.locator("#ref-add").click()
                page.wait_for_function("document.querySelectorAll('.ref-plan').length===3")
                assert page.locator("#r39-inline-reference #ref-wave").is_visible()
                page.locator(".ref-plan").last.get_by_text("Editar ritmo").click()
                page.wait_for_function("document.querySelectorAll('.rh-hit').length>0")
                page.locator("#rh-velocity").fill("75");page.locator("#rh-instrument").select_option("bumbo");page.locator("#rh-change").click()
                page.locator("#rh-instrument").select_option("chimbal");page.locator("#rh-add").click()
                assert page.locator('.rh-hit[data-instrument="bumbo"]').count()>=1
                assert page.locator('.rh-hit[data-instrument="chimbal"]').count()>=1
                page.locator("#rh-timbre").select_option("bumbo")
                page.locator("#rh-bpm").fill("96")
                page.locator("#rh-swing").fill("66")
                page.locator("#rh-strength").fill("0")
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/pulsos_referencia") and r.request.post_data_json.get("acao")=="alinhar") as aligned:
                    page.locator("#rh-quantize").click()
                assert aligned.value.ok,aligned.value.text()
                page.wait_for_function("!document.querySelector('#rh-preview').disabled")
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/pulsos_referencia") and r.request.method=="POST") as rhythm_preview:
                    page.locator("#rh-preview").click()
                assert rhythm_preview.value.ok,rhythm_preview.value.text()
                assert any(e[1]==75 and len(e)==3 and e[2]=="bumbo" for e in rhythm_preview.value.request.post_data_json["pulsos"])
                assert any(len(e)==3 and e[2]=="chimbal" for e in rhythm_preview.value.request.post_data_json["pulsos"])
                assert rhythm_preview.value.json()["timbre"]=="bumbo"
                assert rhythm_preview.value.request.post_data_json["bpm"]==96
                page.screenshot(path=str(dest/"30_andamento_swing_1920x1080.png"))
                page.wait_for_function("document.querySelector('#rh-status').textContent.includes('Pré-escuta pronta')")
                page.screenshot(path=str(dest/"27_editor_ritmico_1920x1080.png"))
                page.screenshot(path=str(dest/"29_kit_percussivo_1920x1080.png"))
                page.locator("#rh-solo").select_option("chimbal")
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/pulsos_referencia") and r.request.post_data_json.get("acao")=="preescutar") as solo_preview:
                    page.locator("#rh-preview").click()
                assert solo_preview.value.ok and solo_preview.value.json()["instrumento"]=="chimbal"
                page.wait_for_function("!document.querySelector('#rh-export').disabled")
                with page.expect_response(lambda r:r.url.endswith("/api/editor_musical/pulsos_referencia") and r.request.post_data_json.get("acao")=="pistas") as exported:
                    page.locator("#rh-export").click()
                assert exported.value.ok,exported.value.text()
                page.wait_for_function("document.querySelectorAll('#rh-downloads a').length>=3")
                page.screenshot(path=str(dest/"31_pistas_percussao_1920x1080.png"))
                page.locator("#rh-save").click()
                page.wait_for_function("!document.querySelector('#overlay').classList.contains('show')")
                page.locator("#cmp-ref-arrangement").click()
                page.wait_for_function("document.querySelectorAll('.ref-arr-band').length===3")
                page.screenshot(path=str(dest/"28_melodia_ritmo_arranjo_1920x1080.png"))
                page.locator("#modal .modal-f button").first.click()

                page.add_style_tag(content="html,body{height:auto!important;overflow:visible!important} .stage{overflow:visible!important;flex:none!important} .screen.active{max-height:none!important}")
                page.screenshot(path=str(dest/"16_editor_musical_teste_completo.png"),full_page=True)
                browser.close()
                print("OK editor: estilos acumulativos, 7 ondas PCM, seleção, letra de referência, ganho FFmpeg e contrato repaint.")
        finally:server.shutdown()
if __name__=="__main__":main()
