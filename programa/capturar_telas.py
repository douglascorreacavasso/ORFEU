"""Captura telas reais do frontend servido pelo backend local.
Uso: python -m pip install playwright; python -m playwright install chromium;
python capturar_telas.py http://127.0.0.1:7860 [pasta].
Não inicia treinamento, não simula respostas, não altera arquivos do usuário."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

SCREENS = [
    ("inicio",None,"01_inicio"),("treino",None,"02_treinamento"),
    ("compositor",None,"03_criar_musica"),("voz","texto","04_texto_audio"),
    ("voz","clonar","05_clonagem"),("voz","estudio","06_estudio_vozes"),
    ("dj",None,"07_dj"),("beatbox",None,"08_beatbox"),("mixer",None,"09_estudio"),
    ("codigo",None,"10_codigo"),("lab",None,"11_laboratorio"),("video",None,"12_video"),
    ("biblioteca",None,"13_biblioteca"),("motores",None,"14_motores"),
    ("orquestrador",None,"15_orquestrador"),("qualidade",None,"16_qualidade_sonora"),("smr",None,"20_mesa_smr")
]
def main():
    url=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:7860"
    dest=Path(sys.argv[2] if len(sys.argv)>2 else "prints_reais")
    dest.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={"width":1600,"height":1000})
        page.add_init_script("localStorage.setItem('orfeu_tour_off','1')")
        page.goto(url,wait_until="domcontentloaded")
        page.wait_for_function("typeof window.irPara === 'function'")
        failures=[]
        for screen,tab,name in SCREENS:
            try:
                page.evaluate("(id)=>window.irPara(id)",screen)
                panel=page.locator("#scr-"+("codigo" if screen in ("dj","beatbox") else screen))
                panel.wait_for(state="visible",timeout=10000)
                if tab:
                    panel.locator('[data-voztab="'+tab+'"]').click()
                page.wait_for_timeout(1000)
                # Capture the actual viewport and an expanded view of the scrolling stage.
                page.screenshot(path=str(dest/(name+".png")))
                page.add_style_tag(content="html,body{height:auto!important;overflow:visible!important} .stage{overflow:visible!important;flex:none!important} .screen.active{max-height:none!important}")
                page.screenshot(path=str(dest/(name+"_completa.png")),full_page=True)
                page.evaluate("document.querySelectorAll('style').forEach(s=>{if(s.textContent.includes('.screen.active{max-height:none!important}'))s.remove()})")
                print("OK",name)
            except Exception as exc:
                failures.append(name)
                print("FALHA",name,exc)
        browser.close()
        if failures:
            raise SystemExit("Capturas incompletas: "+", ".join(failures))
if __name__=="__main__":
    main()
