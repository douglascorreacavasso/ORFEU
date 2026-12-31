"""Interface real com acervo PCM sintético e backend de arranjo real."""
import tempfile
import os
import threading
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from flask import Flask, send_from_directory, jsonify
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from arranjo import registrar
from midi_studio import registrar as registrar_midi
from loops_studio import registrar as registrar_loops
from smr_studio import registrar as registrar_smr
from sessao_local import registrar as registrar_sessao


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp);web=Path(__file__).resolve().parent/"web"
        t=np.arange(48000*3)/48000
        sf.write(out/"teste.wav",.2*np.sin(2*np.pi*440*t),48000,subtype="FLOAT")
        app=Flask(__name__,static_folder=None)
        @app.get("/")
        def home():return send_from_directory(web,"index.html")
        @app.get("/web/<path:p>")
        def assets(p):return send_from_directory(web,p)
        @app.get("/gerados/<path:p>")
        def audio(p):return send_from_directory(out,p)
        @app.get("/api/biblioteca")
        def bib():return jsonify(sons=[{"url":"/gerados/teste.wav","nome":"Tom sintético 440 Hz","tipo":"musica"}])
        registrar(app,out,imageio_ffmpeg.get_ffmpeg_exe,lambda *a,**k:None)
        registrar_midi(app,out,lambda *a,**k:None)
        registrar_loops(app,out,imageio_ffmpeg.get_ffmpeg_exe,lambda *a,**k:None)
        registrar_smr(app,out,out/'dados',imageio_ffmpeg.get_ffmpeg_exe,lambda *a,**k:None)
        registrar_sessao(app,out/'dados',out)
        server=make_server("127.0.0.1",0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(**({"executable_path":os.environ["ORFEU_CHROMIUM"]} if os.environ.get("ORFEU_CHROMIUM") else {}));page=browser.new_page(viewport={"width":1920,"height":1080})
                page.add_init_script("localStorage.setItem('orfeu_tour_off','1')")
                page.goto("http://127.0.0.1:"+str(server.server_port))
                page.evaluate("window.irPara('mixer')")
                page.locator('[data-studio="tracks"]').click()
                page.locator("#ar-source").select_option("/gerados/teste.wav")
                page.locator("#ar-add").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===1")
                assert page.evaluate("Math.abs(document.querySelector('#ar-timeline .ar-lane').getBoundingClientRect().left-document.querySelector('#ar-timeline .ar-lane[data-track]').getBoundingClientRect().left)<1")
                page.locator("#ar-split-at").fill("1");page.locator("#ar-split").click()
                assert page.locator(".ar-clip").count()==2
                page.locator("#ar-undo").click()
                assert page.locator(".ar-clip").count()==1
                page.locator("#ar-redo").click()
                assert page.locator(".ar-clip").count()==2
                page.locator("#ar-auto-box summary").click()
                page.locator("#ar-auto-time").fill("0")
                page.locator("#ar-auto-value").fill("-12")
                page.locator("#ar-auto-add").click()
                page.locator("#ar-auto-time").fill("2")
                page.locator("#ar-auto-value").fill("0")
                page.locator("#ar-auto-add").click()
                assert page.locator("#ar-auto-svg circle").count()==2
                page.locator("#ar-undo").click()
                assert page.locator("#ar-auto-svg circle").count()==1
                page.locator("#ar-redo").click()
                assert page.locator("#ar-auto-svg circle").count()==2
                page.locator(".ar-clip").first.press("Enter")
                page.locator("#ar-warp-box summary").click()
                page.locator("#ar-warp-rows tr").last.locator('[data-warp-key="destino_ms"]').fill("1.5")
                page.locator("#ar-warp-apply").click()
                page.wait_for_function("document.querySelector('#ar-warp-state').textContent.includes('Warp ativo')")
                assert page.locator("#ar-split").is_disabled()
                page.locator("#ar-undo").click()
                page.wait_for_function("!document.querySelector('.ar-clip').textContent.includes('WARP')")
                page.locator("#ar-redo").click()
                page.wait_for_function("document.querySelector('.ar-clip').textContent.includes('WARP')")
                page.locator("#ar-fx-box summary").click()
                page.locator("#ar-fx-bus-add").click()
                page.locator("#ar-fx-type").select_option("limiter")
                page.locator("#ar-fx-add").click()
                page.locator("#ar-fx-target").select_option(index=0)
                page.locator("#ar-fx-route").select_option(index=1)
                page.locator("#ar-fx-type").select_option("eq")
                page.locator("#ar-fx-add").click()
                assert page.locator("#ar-fx-chain input[type=checkbox]").count()==1
                page.locator("#ar-title").fill("Teste sintético");page.locator("#ar-title").dispatch_event("change")
                page.locator("#ar-save").click()
                page.wait_for_function("document.querySelector('#ar-status').textContent.includes('salvo em disco')")
                page.reload();page.evaluate("window.irPara('mixer')")
                page.locator('[data-studio="tracks"]').click()
                page.wait_for_function("document.querySelector('#ar-projects').options.length>1")
                page.locator("#ar-projects").select_option(index=1);page.locator("#ar-open").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===2")
                assert page.locator("#ar-auto-svg circle").count()==2
                assert "WARP" in page.locator(".ar-clip").first.inner_text()
                page.locator("#ar-fx-box summary").click()
                assert page.locator("#ar-fx-route").input_value()
                assert page.locator("#ar-fx-chain input[type=checkbox]").count()==1
                page.locator(".ar-clip").first.press("Enter")
                page.locator("#ar-warp-box summary").click()
                assert page.locator("#ar-warp-rows tr").last.locator('[data-warp-key="destino_ms"]').input_value()=="1.5"
                page.locator("#ar-auto-box summary").click()
                page.locator("#ar-render").click()
                page.wait_for_function("document.querySelector('#ar-status').textContent.includes('Render pronto')")
                assert page.locator("#ar-download").get_attribute("href").endswith(".wav")
                page.locator("#ar-fields").scroll_into_view_if_needed()
                Path("prints_reais").mkdir(exist_ok=True)
                page.screenshot(path="prints_reais/17_arranjo_sintetico.png")
                page.locator('[data-studio="midi"]').click()
                page.locator("#ms-pitch").fill("69")
                page.locator("#ms-add").click()
                assert "1 notas" in page.locator("#ms-count").text_content(), page.locator("#ms-status").text_content()
                page.locator("#ms-undo").click()
                assert "0 notas" in page.locator("#ms-count").text_content()
                page.locator("#ms-redo").click()
                page.locator("#ms-patch-box summary").click()
                page.locator("#ms-preset").select_option("pad")
                page.locator("#ms-preset-load").click()
                page.locator("#ms-patch-apply").click()
                assert "1 canais personalizados" in page.locator("#ms-patch-state").text_content()
                page.locator("#ms-render").click()
                page.wait_for_function("document.querySelector('#ms-status').textContent.includes('WAV float pronto')")
                assert page.locator("#ms-wav").get_attribute("href").endswith(".wav")
                with page.expect_download() as dl:
                    page.locator("#ms-export").click()
                path=out/"roundtrip.mid";dl.value.save_as(str(path))
                assert path.read_bytes().startswith(b"MThd")
                page.locator("#ms-fields").scroll_into_view_if_needed()
                page.screenshot(path="prints_reais/18_midi_sintetico.png")
                page.locator("#ms-arrange").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===3")
                page.locator('[data-studio="loops"]').click()
                page.locator("#lp-preset").click()
                assert page.locator("#lp-grid button.lp-step.active").count()==14
                page.locator("#lp-undo").click()
                assert page.locator("#lp-grid button.lp-step.active").count()==0
                page.locator("#lp-redo").click()
                page.locator("#lp-render").click()
                page.wait_for_function("document.querySelector('#lp-status').textContent.includes('Loop pronto')")
                assert page.locator("#lp-wav").get_attribute("href").endswith(".wav")
                with page.expect_download() as loopdl:
                    page.locator("#lp-midi").click()
                looppath=out/"loop.mid";loopdl.value.save_as(str(looppath))
                assert looppath.read_bytes().startswith(b"MThd")
                page.locator("#lp-fields").scroll_into_view_if_needed()
                page.screenshot(path="prints_reais/19_loops_sinteticos.png")
                page.locator("#lp-arrange").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===4")
                page.evaluate("window.OFTelas.tecnica('smr')")
                page.locator('#r5-smr-tabs [data-r5-perf="export"]').click()
                page.wait_for_function("document.querySelector('#smr-status').textContent.includes('Pronto')")
                page.locator("#smr-duracao").fill("4")
                page.locator("#smr-fade").fill(".1")
                page.locator("#smr-tl-init").click()
                page.locator("#smr-tl-add").click()
                assert page.locator("#smr-tl-rows input").count()==9
                page.locator("#smr-tl-rows input").nth(5).fill("18")
                page.locator("#smr-tl-rows input").nth(5).press("Tab")
                page.locator("#smr-save").click()
                page.wait_for_function("document.querySelector('#smr-status').textContent.includes('salva')")
                page.locator("#smr-render").click()
                page.wait_for_function("document.querySelector('#smr-status').textContent.includes('concluído')")
                assert page.locator("#smr-download").get_attribute("href").endswith(".wav")
                page.screenshot(path="prints_reais/21_mesa_smr_render.png")
                page.locator("#smr-arrange").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===5")
                page.wait_for_function("document.querySelector('#ms-disk').textContent.includes('Salvo em disco')")
                page.wait_for_function("document.querySelector('#lp-disk').textContent.includes('Salvo em disco')")
                assert page.evaluate("window.ORFEUSessao.setVisual({orfeu_tema:'suave',orfeu_grande:'1',orfeu_tour_off:'1'})")
                # Nova origem HTTP e contexto sem localStorage: a sessão precisa vir do disco.
                server2=make_server("127.0.0.1",0,app,threaded=True)
                threading.Thread(target=server2.serve_forever,daemon=True).start()
                try:
                    restored=browser.new_page(viewport={"width":1920,"height":1080})
                    restored.goto("http://127.0.0.1:"+str(server2.server_port))
                    restored.evaluate("window.irPara('mixer')")
                    restored.wait_for_function("document.querySelector('#ms-disk')?.textContent.includes('recuperado')")
                    restored.wait_for_function("document.querySelector('#lp-disk')?.textContent.includes('recuperado')")
                    assert "1 notas" in restored.locator("#ms-count").text_content()
                    restored.wait_for_function("document.querySelector('#ms-patch-state').textContent.includes('1 canais personalizados')")
                    assert restored.locator("#lp-grid button.lp-step.active").count()==14
                    restored.wait_for_function("document.documentElement.dataset.tema==='suave' && document.documentElement.dataset.grande==='1'")
                    restored.locator('[data-studio="midi"]').click()
                    restored.locator("#ms-fields").scroll_into_view_if_needed()
                    restored.screenshot(path="prints_reais/22_midi_recuperado_nova_porta.png")
                    restored.locator('[data-studio="loops"]').click()
                    restored.locator("#lp-fields").scroll_into_view_if_needed()
                    restored.screenshot(path="prints_reais/23_loops_recuperados_nova_porta.png")
                    restored.close()
                finally:server2.shutdown()
                browser.close()
        finally:server.shutdown()


if __name__=="__main__":main()

