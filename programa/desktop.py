# -*- coding: utf-8 -*-
"""
desktop.py - Abre o ORFEU como PROGRAMA (janela nativa), sem navegador.

Sobe o servidor local numa porta livre (evita o bug de "abre e some")
e mostra a interface numa janela propria via pywebview. Se por algum
motivo a janela nativa falhar, cai pra uma janela de app do Edge/Chrome,
e por ultimo pro navegador padrao. Qualquer erro vai pra orfeu_log.txt.
"""

import os
import sys
import time
import socket
import threading
import traceback

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
LOG = data_path(APP_DIR, "orfeu_log.txt")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass


def porta_livre():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def sobe_servidor(port):
    try:
        from backend import app
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)
    except Exception as e:
        log("Servidor caiu: " + repr(e))
        log(traceback.format_exc())
        globals()["_ERRO_SERVIDOR"] = repr(e)


def _pagina_erro(msg):
    """Se o servidor nao subir, mostramos ISTO em vez de tela preta."""
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><title>ORFEU - erro</title>
<style>body{background:#0A0F1E;color:#E6F0FF;font-family:Segoe UI,system-ui,sans-serif;
padding:40px;line-height:1.6}h1{color:#2FA9FF;font-size:26px}code{background:#152238;
padding:2px 7px;border-radius:5px;color:#5CE1E6}.box{background:#111A2E;border:1px solid #ff5c6c;
border-radius:12px;padding:20px;margin:22px 0}.ok{border-color:#2FA9FF}li{margin:8px 0}</style>
</head><body>
<h1>O ORFEU nao conseguiu iniciar</h1>
<div class="box"><b>Motivo tecnico:</b><br><code>%s</code></div>
<div class="box ok">
<b>Como resolver (1 minuto):</b>
<ol>
<li>Feche esta janela.</li>
<li>Apague a pasta <code>venv</code> que esta junto do ORFEU.</li>
<li>Rode o <code>INSTALAR.bat</code> de novo e espere terminar.</li>
<li>No fim ele mostra um RESUMO dizendo o que ficou OK.</li>
</ol>
Se falhar de novo, me mande o arquivo <code>setup_log.txt</code>.
</div>
</body></html>""" % msg


def _servir_erro(port, msg):
    """Sobe um servidorzinho so para mostrar a pagina de erro."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    html = _pagina_erro(msg).encode("utf-8")

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html)

        def log_message(self, *a):
            pass

    try:
        HTTPServer(("127.0.0.1", port), H).serve_forever()
    except Exception:
        pass


def espera_online(url, tentativas=60):
    import urllib.request
    for _ in range(tentativas):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.25)
    return False


def abre_janela_nativa(url):
    import webview
    class Janela:
        def minimizar(self):
            janela.minimize()
            return True
        def alternar(self):
            if sys.platform == 'win32':
                from System.Windows.Forms import FormWindowState
                if janela.native.WindowState == FormWindowState.Maximized:
                    janela.restore()
                else:
                    janela.maximize()
                return True
            return False
        def fechar(self):
            janela.destroy()
            return True
        def arrastar(self):
            if sys.platform != 'win32':
                return False
            import ctypes
            from System import Action
            n = janela.native
            def drag():
                ctypes.windll.user32.ReleaseCapture()
                ctypes.windll.user32.SendMessageW(int(n.Handle.ToInt64()), 0xA1, 2, 0)
            n.BeginInvoke(Action(drag))
            return True
        def redimensionar(self, w, h):
            janela.resize(max(940, min(4096, int(w))), max(640, min(2160, int(h))))
            return True

    def moldura(sender=None, args=None):
        from System.Drawing import Region
        from System.Drawing.Drawing2D import GraphicsPath
        from System.Windows.Forms import FormWindowState
        n = janela.native
        old = n.Region
        if n.WindowState == FormWindowState.Maximized:
            n.Region = None
        else:
            w, h = int(n.Width), int(n.Height)
            if w < 30 or h < 30:
                return
            r = 14
            g = GraphicsPath()
            g.AddArc(0, 0, 2*r, 2*r, 180, 90)
            g.AddLine(r, 0, w-r, 0)
            g.AddArc(w-2*r, 0, 2*r, 2*r, 270, 90)
            g.AddLine(w,r,w,h-r)
            g.AddArc(w-2*r,h-2*r,2*r,2*r,0,90)
            g.AddLine(w-r,h,r,h)
            g.AddArc(0,h-2*r,2*r,2*r,90,90)
            g.AddLine(0,h-r,0,r)
            g.CloseFigure()
            n.Region = Region(g)
            g.Dispose()
        if old is not None:
            old.Dispose()

    def decoracao():
        if sys.platform != 'win32':
            return
        try:
            from System import Action
            n = janela.native
            def configure():
                n.Resize += moldura
                moldura()
            if not getattr(decoracao, 'aplicada', False):
                decoracao.aplicada = True
                n.BeginInvoke(Action(configure))
        except Exception as e:
            log('Moldura nativa: ' + repr(e))

    janela = webview.create_window("ORFEU", url, width=1320, height=860,
                          min_size=(940, 640), frameless=sys.platform=='win32',
                          easy_drag=False, js_api=Janela(),
                          background_color="#0E0B14")
    def controles():
        if sys.platform == 'win32':
            try:
                janela.evaluate_js("""
(() => {
 const top=document.querySelector('.topbar'), brand=document.querySelector('.brand');
 if(!top || !brand || document.getElementById('orfeu-native-window-controls'))return false;
 const css=document.createElement('style');css.id='orfeu-native-window-style';
 css.textContent='.orfeu-native-window-controls{display:flex;flex-shrink:0;align-items:center;margin-left:5px;border-left:1px solid #33475b;padding-left:6px;gap:3px}.orfeu-native-window-controls button{color:#a5b8c9;background:transparent;border:1px solid transparent;border-radius:5px;width:28px;height:28px;cursor:pointer;font-size:15px}.orfeu-native-window-controls button:hover{border-color:#426b85;background:#243e55}.orfeu-native-window-controls button[data-win="close"]:hover{background:#a44254;color:white}.orfeu-native-resize{position:fixed;right:0;bottom:0;width:12px;height:12px;cursor:nwse-resize;z-index:2147483647;background:linear-gradient(135deg,transparent 45%,#426b85 45%,#426b85 57%,transparent 57%,transparent 71%,#426b85 71%,#426b85 83%,transparent 83%)}';
 document.head.append(css);
 const bar=document.createElement('div');bar.id='orfeu-native-window-controls';bar.className='orfeu-native-window-controls';
 for(const [id,label,text,method] of [['min','Minimizar','−','minimizar'],['max','Maximizar ou restaurar','□','alternar'],['close','Fechar','×','fechar']]){
   const b=document.createElement('button');b.type='button';b.dataset.win=id;b.title=label;b.setAttribute('aria-label',label);b.textContent=text;
   b.addEventListener('click',()=>window.pywebview?.api?.[method]?.());bar.append(b);
 }
 top.append(bar);brand.style.cursor='move';brand.addEventListener('mousedown',e=>{if(e.button===0)window.pywebview?.api?.arrastar?.()});
 const grip=document.createElement('div');grip.className='orfeu-native-resize';grip.setAttribute('aria-label','Redimensionar janela');document.body.append(grip);
 grip.addEventListener('pointerdown',e=>{if(e.button!==0)return; e.preventDefault(); const start=[e.screenX,e.screenY,innerWidth,innerHeight];grip.setPointerCapture(e.pointerId);const finish=f=>{grip.removeEventListener('pointerup',finish);window.pywebview?.api?.redimensionar?.(start[2]+f.screenX-start[0],start[3]+f.screenY-start[1])};grip.addEventListener('pointerup',finish,{once:true})});
 return true;
})()
""")
            except Exception as e:
                log('Controles nativos: ' + repr(e))
    janela.events.loaded += decoracao
    janela.events.loaded += controles
    webview.start()

def abre_app_mode(url):
    """Fallback: janela de aplicativo do Edge/Chrome (parece programa, sem abas)."""
    import subprocess
    from portabilidade import browsers
    candidatos=browsers()
    for exe in candidatos:
        if os.path.exists(exe):
            subprocess.Popen([exe, "--app=" + url, "--window-size=1320,860"])
            return True
    return False


def main():
    log("=== ORFEU iniciando ===")
    port = porta_livre()
    url = "http://127.0.0.1:{}".format(port)
    log("porta: {}".format(port))

    threading.Thread(target=sobe_servidor, args=(port,), daemon=True).start()

    if not espera_online(url):
        # o servidor nao subiu: em vez de TELA PRETA, mostra o motivo e a solucao
        msg = globals().get("_ERRO_SERVIDOR", "o servidor local nao respondeu")
        log("Servidor nao respondeu. Mostrando pagina de erro: " + str(msg))
        port2 = porta_livre()
        threading.Thread(target=_servir_erro, args=(port2, str(msg)), daemon=True).start()
        url = "http://127.0.0.1:{}".format(port2)
        espera_online(url, 20)

    # 1) janela nativa
    try:
        abre_janela_nativa(url)
        # O servidor local usa thread daemon; não verificar motores nem esperar
        # diagnósticos ao sair da janela nativa.
        return
    except Exception as e:
        log("pywebview falhou: " + repr(e))

    # 2) app mode (Edge/Chrome)
    try:
        if abre_app_mode(url):
            log("Aberto em modo app (Edge/Chrome). Mantendo servidor vivo.")
            while True:
                time.sleep(1)
    except Exception as e:
        log("app mode falhou: " + repr(e))

    # 3) navegador padrao
    try:
        import webbrowser
        webbrowser.open(url)
        log("Aberto no navegador padrao. Mantendo servidor vivo.")
        while True:
            time.sleep(1)
    except Exception as e:
        log("tudo falhou: " + repr(e))


if __name__ == "__main__":
    main()
