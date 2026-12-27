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
        from r5_visual_register import register_visual
        register_visual(app)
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



def _topo_orfeu(win):
    # A interface já fornece os controles. Alterar apenas a região externa.
    if sys.platform != 'win32' or not hasattr(win.events, 'before_show'):
        return
    def attach():
        from System.Drawing import Region
        from System.Drawing.Drawing2D import GraphicsPath
        from System.Windows.Forms import FormWindowState
        form = win.native
        def resize(*args):
            if form.IsDisposed or form.WindowState == FormWindowState.Minimized:
                return
            w, h = int(form.Width), int(form.Height)
            if w < 64 or h < 64:
                return
            if form.WindowState == FormWindowState.Maximized:
                form.Region = None
                return
            r = min(30, round(14 * int(getattr(form, 'DeviceDpi', 96)) / 96))
            shape = GraphicsPath()
            try:
                shape.AddArc(0, 0, 2*r, 2*r, 180, 90)
                shape.AddArc(w-2*r, 0, 2*r, 2*r, 270, 90)
                shape.AddLine(w, r, w, h)
                shape.AddLine(w, h, 0, h)
                shape.CloseFigure()
                form.Region = Region(shape)
            finally:
                shape.Dispose()
        form.Resize += resize
        resize()
    win.events.before_show += attach

def abre_janela_nativa(url):
    import webview
    from native_window_r5 import NativeOrfeuApi
    api=NativeOrfeuApi()
    win=webview.create_window("ORFEU - estudio", url, js_api=api,
                          width=1320, height=860, min_size=(940, 640),
                          frameless=True, easy_drag=False, resizable=True,
                          background_color="#0E0B14")
    _topo_orfeu(win)
    api._bind(win)
    webview.start()  # bloqueia ate fechar a janela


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
