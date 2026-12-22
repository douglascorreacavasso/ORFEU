"""Playwright de bancada, apenas contra servidor loopback e WAV sintético."""
import argparse
import math
import struct
import tempfile
import wave
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

def main():
    a=argparse.ArgumentParser()
    a.add_argument("port",type=int)
    a.add_argument("screenshot",type=Path)
    opts=a.parse_args()
    url=f"http://127.0.0.1:{opts.port}/"
    with tempfile.TemporaryDirectory() as d, sync_playwright() as p:
        f=Path(d)/"subgrave-sintetico.wav"
        with wave.open(str(f),"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes(struct.pack("<20000h",*[int(32767*(.055*math.sin(2*math.pi*245*i/16000)+.031*math.sin(2*math.pi*28*i/16000))) for i in range(20000)]))
        b=p.chromium.launch(channel="msedge",headless=True)
        ctx=b.new_context(viewport={"width":1440,"height":1000})
        external=[]
        def throttle(route):
            u=route.request.url
            if u.startswith(url):return route.continue_()
            external.append(u.split("://",1)[0]);route.abort()
        ctx.route("**/*",throttle)
        page=ctx.new_page()
        errors=[]; page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url,wait_until="domcontentloaded")
        page.locator("div[data-go=qualidade]").first.click()
        expect(page.locator("#qs-file")).to_be_attached()
        page.locator("#qs-file").set_input_files(str(f))
        button=page.get_by_role("button",name="Triagem neural (experimental)")
        expect(button).to_be_visible(timeout=30000)
        with page.expect_response(lambda r:r.url.endswith("triagem-neural") and r.request.method=="POST") as response:
            button.click()
        result=response.value.json()
        assert response.value.status==200 and result["modelo"]=="orfeu.mlp-audio-triagem.v1"
        assert result["aplicou_efeito"] is False and result["treinou"] is False
        expect(page.locator("#qs-status")).to_contain_text("nenhum efeito aplicado")
        page.screenshot(path=str(opts.screenshot),full_page=False,animations="disabled")
        assert not errors,errors
        print({"entrada_real":"Qualidade sonora > triagem neural","status":result["estado"],"efeito":False,"erros_js":len(errors),"rede_externa_abortada":len(external)})
        b.close()
if __name__=="__main__":main()
