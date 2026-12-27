"""Interface real: CRUD SQLite, exportação e envio da seleção ao Arranjador."""
import json
import os
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from data_root import new_root

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/"dados";new_root(root)
        os.environ["ORFEU_DATA_DIR"]=str(root)
        import backend
        import numpy as np
        import soundfile as sf
        sf.write(root/"gerados"/"tom.wav",.1*np.sin(2*np.pi*440*np.arange(48000)/48000),48000)
        backend.BIB.add_som("Tom de ensaio","/gerados/tom.wav",tipo="musica")
        server=make_server("127.0.0.1",0,backend.app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(**({"executable_path":os.environ["ORFEU_CHROMIUM"]} if os.environ.get("ORFEU_CHROMIUM") else {}))
                page=browser.new_page(viewport={"width":1920,"height":1080})
                page.add_init_script("localStorage.setItem('orfeu_tour_off','1')")
                page.goto("http://127.0.0.1:"+str(server.server_port))
                page.evaluate("window.irPara('inicio')")
                page.wait_for_function("document.querySelector('#pj-status')?.textContent.includes('pronta')")
                page.locator("#pj-name").fill("Meu projeto de ensaio")
                page.locator("#pj-create").click()
                page.wait_for_function("document.querySelector('#pj-status').textContent.includes('criado em SQLite')")
                page.locator("#pj-source").select_option("/gerados/tom.wav")
                page.locator("#pj-add").click()
                page.wait_for_function("document.querySelector('#pj-status').textContent.includes('Referência adicionada')")
                assert page.locator("#pj-items input[type=checkbox]").count()==1
                page.locator("#pj-name").fill("Sessão renomeada")
                page.locator("#pj-rename").click()
                page.wait_for_function("document.querySelector('#pj-status').textContent.includes('renomeado')")
                page.reload()
                page.evaluate("window.irPara('inicio')")
                page.wait_for_function("document.querySelector('#pj-name')?.value==='Sessão renomeada'")
                page.wait_for_function("document.querySelector('#pj-status')?.textContent.includes('pronta')")
                with page.expect_download() as download:
                    page.locator('#continuar a[href="/api/projetos/exportar"]').click()
                path=Path(tmp)/"exportado.json";download.value.save_as(str(path))
                assert json.loads(path.read_text(encoding="utf-8"))["projetos"][0]["itens"]==["/gerados/tom.wav"]
                Path("prints_reais").mkdir(exist_ok=True)
                page.locator("#continuar").scroll_into_view_if_needed()
                page.screenshot(path="prints_reais/24_central_projetos_sqlite.png")
                page.locator("#pj-arrange").click()
                page.wait_for_function("document.querySelectorAll('.ar-clip').length===1")
                page.locator('[data-studio="tracks"]').click()
                page.locator("#st-arranjo").scroll_into_view_if_needed()
                page.screenshot(path="prints_reais/25_projeto_no_arranjador.png")
                page.evaluate("window.irPara('inicio')")
                page.locator("#pj-items button").filter(has_text="Retirar referência").click()
                page.wait_for_function("document.querySelector('#pj-status').textContent.includes('Referência retirada')")
                assert (root/"gerados"/"tom.wav").is_file()
                page.on("dialog",lambda dialog:dialog.accept())
                page.locator("#pj-delete").click()
                page.wait_for_function("document.querySelector('#pj-status').textContent.includes('Projeto excluído')")
                assert (root/"gerados"/"tom.wav").is_file()
                browser.close()
        finally:
            server.shutdown()
            os.environ.pop("ORFEU_DATA_DIR",None)
if __name__=="__main__":main()
