"""CAIN Studio — local desktop launcher and executable self-test."""
# Janela do Windows • infraestrutura Codex, 27/12/2026
def janela_desktop(win):
    """Windows. Reutiliza o cabeçalho do aplicativo, sem título duplicado."""
    import sys
    if sys.platform != 'win32' or not hasattr(win.events, 'before_show'):
        return win

    def comando_janela_v2(action):
        import ctypes as c
        from ctypes import wintypes as w
        u = c.WinDLL('user32')
        h = w.HWND(win.native.Handle.ToInt64())
        if action in ('min', 'max', 'close'):
            cmd = {'min':0xf020,'max':0xf120 if u.IsZoomed(h) else 0xf030,'close':0xf060}
            u.PostMessageW(h, 0x112, cmd[action], 0)
        elif action == 'move':
            u.PostMessageW(h, 0xA1, 2, 0)
        elif win.resizable and not u.IsZoomed(h):
            hit = {'w':10,'e':11,'n':12,'nw':13,'ne':14,'s':15,'sw':16,'se':17}
            if action in hit:
                u.PostMessageW(h, 0xA1, hit[action], 0)

    attached = False
    def attach():
        nonlocal attached
        if attached:
            return
        from System.Drawing import Region
        from System.Drawing.Drawing2D import GraphicsPath
        from System.Windows.Forms import FormWindowState, FormBorderStyle, Screen
        form = win.native
        def resize(*args):
            if form.IsDisposed or form.WindowState == FormWindowState.Minimized:
                return
            w, h = int(form.Width), int(form.Height)
            if min(w, h) < 64:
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
        def monitor(*args):
            if form.WindowState == FormWindowState.Normal:
                form.MaximizedBounds = Screen.FromControl(form).WorkingArea
        form.FormBorderStyle = getattr(FormBorderStyle, 'None')
        attached = True
        form.Resize += resize
        form.LocationChanged += monitor
        monitor()
        resize()

    def loaded():
        if not win.evaluate_js(r"""
(() => {
 if (document.getElementById('desktop-controls-v2')) return true;
 const api = window.pywebview?.api;
 if (!api?.comando_janela_v2) return false;
 const send = action => api.comando_janela_v2(action);
 const box = document.createElement('div');
 box.id = 'desktop-controls-v2';
 box.setAttribute('role','group');
 box.setAttribute('aria-label','Janela');
 box.style.cssText='display:flex;align-items:center;gap:4px;position:fixed;right:10px;top:8px;z-index:2147483646;color:#fff;user-select:none';
 const grip=document.createElement('span');
 grip.textContent='⠿';
 grip.title='Arrastar janela';
 grip.style.cssText='cursor:move;font:20px/28px Segoe UI Symbol,sans-serif;padding:0 4px;color:inherit';
 box.append(grip);
 for (const [act,icon,label] of [['min','−','Minimizar'],['max','□','Maximizar ou restaurar'],['close','×','Fechar']]) {
   const b=document.createElement('button');
   b.type='button'; b.title=label; b.setAttribute('aria-label',label);
   b.textContent=icon;
   b.style.cssText='all:initial;box-sizing:border-box;display:grid;place-items:center;width:30px;height:30px;cursor:pointer;font:16px/1 Segoe UI,sans-serif;color:inherit;border:1px solid #8886;border-radius:8px;background:#8882';
   b.onmouseenter=()=>b.style.background=act==='close'?'#c03232':'#8885';
   b.onmouseleave=()=>b.style.background='#8882';
   b.onfocus=()=>b.style.outline='2px solid currentColor';
   b.onblur=()=>b.style.outline='';
   b.onclick=e=>{e.stopPropagation();send(act)};
   box.append(b);
 }
 document.body.append(box);
 let head;
 function sync(){
   const next=document.querySelector('header') || document.querySelector('header,.topbar,.topo,.top,.titulo');
   if(next && next!==head){
     head=next;
     head.style.setProperty('padding-right','148px','important');
     head.style.setProperty('box-sizing','border-box','important');
     if(getComputedStyle(head).display==='flex') head.style.flexWrap='wrap';
   }
   const bounds=head?.getBoundingClientRect();
   box.style.top=(bounds && bounds.top>=-1 && bounds.top<32 ? Math.max(5,bounds.top+(Math.min(62,bounds.height)-30)/2):7)+'px';
   box.style.color=head?getComputedStyle(head).color:'white';
   box.style.background=(!bounds || bounds.bottom<34 || bounds.top>32)?'#202329':'transparent';
   if(box.style.background==='#202329'||box.style.background==='rgb(32, 35, 41)') box.style.color='white';
   box.style.borderRadius='8px';
   box.hidden=!!document.fullscreenElement;
   box.style.display=box.hidden?'none':'flex';
 }
 sync();
 window.addEventListener('resize',sync);
 document.addEventListener('fullscreenchange',sync);
 window.addEventListener('scroll',sync,{passive:true});
 new MutationObserver(()=>{if(!head?.isConnected)sync();if(!box.isConnected)document.body.append(box)}).observe(document.body,{childList:true,subtree:true});
 document.addEventListener('mousedown',e=>{
   if(e.button!==0 || e.target.closest('button,input,textarea,a,select,[role=button],[onclick],[contenteditable],label,canvas,svg,.chip,[data-action]'))return;
   if(e.target===grip || e.target===head || (head?.contains(e.target)&&e.target.matches('h1,h2,.brand,.marca,strong,small'))){
     e.preventDefault();send(e.detail===2?'max':'move');
   }
 });
 for(const [edge,style] of Object.entries({n:'top:0;left:6px;right:6px;height:4px',s:'bottom:0;left:6px;right:6px;height:4px',w:'left:0;top:6px;bottom:6px;width:4px',e:'right:0;top:6px;bottom:6px;width:4px',sw:'left:0;bottom:0',se:'right:0;bottom:0',nw:'left:0;top:0',ne:'right:0;top:0'})){
   const el=document.createElement('div');
   el.style.cssText='position:fixed;z-index:2147483647;cursor:'+edge+'-resize;'+style+(edge.length===2?';width:9px;height:9px':'');
   el.onmousedown=e=>{if(!e.button){e.preventDefault();send(edge)}};
   document.body.append(el);
 }
 return true;
})()

"""):
            return
        from System import Action
        win.native.Invoke(Action(attach))

    win.expose(comando_janela_v2)
    win.events.loaded += loaded
    return win




from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.request import urlopen, Request
from io import BytesIO
from zipfile import ZipFile
import hashlib
import base64
import json
import os
import sys
import threading
import subprocess
import tempfile
import traceback
from extract_input import extract_document

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
def asset_path(name):
    if getattr(sys, "frozen", False):
        return ROOT / name
    return ROOT / ("motores" if name in {"core.js", "laboratory.js", "grafo_aprendizado.js", "creative_briefs.js"} else "interface") / name
ASSETS = {"fusion.html", "fusion-ui.js", "lab.html", "style.css", "app.js", "core.js", "multiverse.html", "multiverse.js", "multiverse-worker.js", "laboratory.js", "grafo_aprendizado.js", "briefs.html", "briefs-ui.js", "creative_briefs.js"}
DATA = Path.home() / ".cain-autotelic"
URL = "http://127.0.0.1:8765/lab.html"
MODEL_DIR = DATA / "models"
MODEL_EXE = MODEL_DIR / "perception" / "CAIN-Percepcao.exe"
MODEL_WEIGHTS = MODEL_DIR / "dinov2-small-int8.onnx"
MODEL_LOCK = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = self.path.split("?", 1)[0].lstrip("/")
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or name not in ASSETS:
            self.send_error(404)
            return
        try:
            data = asset_path(name).read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", {"fusion.html":"text/html; charset=utf-8","fusion-ui.js":"application/javascript; charset=utf-8","lab.html": "text/html; charset=utf-8", "style.css": "text/css; charset=utf-8", "app.js": "application/javascript; charset=utf-8", "core.js": "application/javascript; charset=utf-8", "grafo_aprendizado.js": "application/javascript; charset=utf-8", "laboratory.js": "application/javascript; charset=utf-8", "multiverse.js": "application/javascript; charset=utf-8", "multiverse-worker.js": "application/javascript; charset=utf-8", "multiverse.html": "text/html; charset=utf-8", "briefs.html": "text/html; charset=utf-8", "briefs-ui.js": "application/javascript; charset=utf-8", "creative_briefs.js": "application/javascript; charset=utf-8"}[name])
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        if self.path not in {"/extract", "/perceive"} or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.path == "/perceive":
                self.perceive(length)
                return
            kind = self.headers.get("X-CAIN-Format", "")
            if not 0 < length <= 20 * 1024 * 1024 or kind not in {"pdf", "docx", "xlsx", "pptx"}:
                self.send_error(400)
                return
            self.connection.settimeout(30)
            result = extract_document(self.rfile.read(length), kind)
            data = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            self.send_error(422, "Falha na extracao")
    def perceive(self, length):
        if not 0 < length <= 20 * 1024 * 1024 or self.headers.get("Content-Type") != "application/octet-stream":
            self.send_error(400)
            return
        if not MODEL_EXE.is_file() or not MODEL_WEIGHTS.is_file():
            self.send_error(503, "Pacote DINOv2 nao instalado")
            return
        if not MODEL_LOCK.acquire(blocking=False):
            self.send_error(429, "Modelo ocupado")
            return
        try:
            self.connection.settimeout(60)
            with tempfile.TemporaryDirectory(prefix="cain-input-") as folder:
                source, output = Path(folder) / "input.img", Path(folder) / "ref.json"
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError("Leitura incompleta")
                source.write_bytes(data)
                # Fixed executable and arguments; no shell, no user-controlled executable.
                subprocess.run([str(MODEL_EXE), "--model", str(MODEL_WEIGHTS), "--image", str(source), "--output", str(output)], check=True, timeout=75, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                body = output.read_bytes()
                if len(body) > 20000:
                    raise ValueError("Mapa muito grande")
                result = json.loads(body)
                if result.get("provenance", {}).get("sha256") != "7cfc69bd1874d20b9dbecdab057f21aeac7b90c2f560bd0fb66af86c78024f62":
                    raise ValueError("Proveniencia invalida")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            self.send_error(422, "Inferencia local falhou")
        finally:
            MODEL_LOCK.release()
    def log_message(self, *args):
        pass

def configure_qa():
    """Explicit QA-only storage override. Default paths/AppID stay unchanged."""
    global DATA, MODEL_DIR, MODEL_EXE, MODEL_WEIGHTS
    markers = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--qa-isolated=")]
    if not markers:
        if "--qa-run" in sys.argv:
            raise RuntimeError("--qa-run requer perfil explicitamente isolado")
        return False
    if len(markers) != 1:
        raise RuntimeError("Perfil QA ambiguo")
    qa = Path(markers[0])
    if not qa.is_absolute() or not (qa / ".cain-studio-isolated-qa").is_file():
        raise RuntimeError("Perfil QA necessita marcador explicito e caminho absoluto")
    qa = qa.resolve()
    real = DATA.resolve()
    if qa == real or real in qa.parents or qa in real.parents:
        raise RuntimeError("Perfil QA conflita com dados originais")
    DATA = qa
    MODEL_DIR = DATA / "models"
    MODEL_EXE = MODEL_DIR / "perception" / "CAIN-Percepcao.exe"
    MODEL_WEIGHTS = MODEL_DIR / "dinov2-small-int8.onnx"
    return True


def offline_copy():
    # A versão do navegador mantém seu próprio armazenamento por origem.
    root=Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return root / "CAIN-R17.html"

def main():
    # Executável de avaliação lado a lado. Não acessa os dados do R5 aberto.
    preview = len(sys.argv) == 1
    if preview:
        perfil = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CAIN-R17-Atelie"
        perfil.mkdir(parents=True, exist_ok=True)
        (perfil / ".cain-studio-isolated-qa").touch(exist_ok=True)
        sys.argv.append("--qa-isolated=" + str(perfil))
    isolated = configure_qa()
    DATA.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        if not asset_path(name).is_file():
            raise RuntimeError("Arquivo ausente: " + name)
    test = "--self-test" in sys.argv
    gui_test = "--gui-test" in sys.argv or "--gui-reopen" in sys.argv
    reopen = "--gui-reopen" in sys.argv
    # Keep the established origin for localStorage; do not silently change ports.
    qa_origin = DATA / "qa-origin-port.txt"
    qa_port = 0
    if isolated and not test and qa_origin.exists():
        qa_port = int(qa_origin.read_text(encoding="ascii").strip())
        if not 1024 <= qa_port <= 65535:
            raise RuntimeError("Porta QA invalida")
    server = ThreadingHTTPServer(("127.0.0.1", 0 if test else qa_port if isolated else 8765), Handler)
    if isolated and not test and not qa_origin.exists():
        with qa_origin.open("x", encoding="ascii") as handle:
            handle.write(str(server.server_port))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        if test:
            offline = offline_copy().read_text(encoding="utf-8")
            if 'id="mind12"' not in offline or 'function demonstrate()' not in offline:
                raise RuntimeError("Cópia offline incompleta")
            hashes = {}
            for name in sorted(ASSETS):
                with urlopen(f"http://127.0.0.1:{server.server_port}/{name}", timeout=5) as response:
                    body = response.read()
                    if body != asset_path(name).read_bytes():
                        raise RuntimeError("Falha na verificação: " + name)
                    hashes[name] = hashlib.sha256(body).hexdigest()
            import webview
            sample = BytesIO()
            with ZipFile(sample, "w") as z:
                z.writestr("word/document.xml", "<document><t>CAIN teste local</t></document>")
            origin = f"http://127.0.0.1:{server.server_port}"
            request = Request(origin + "/extract", data=sample.getvalue(), headers={"Origin": origin, "X-CAIN-Format": "docx", "Content-Type": "application/octet-stream"}, method="POST")
            with urlopen(request, timeout=10) as response:
                extracted = json.load(response)
            if "CAIN teste local" not in extracted.get("text", ""):
                raise RuntimeError("Extração incorporada não funciona")
            (DATA / "self-test.json").write_text(json.dumps({"ok": True, "files": hashes, "documentExtraction": True}), encoding="utf-8")
            return
        import webview
        webview.settings["ALLOW_DOWNLOADS"] = True
        briefs_mode = preview or isolated and ("--qa-briefs-test" in sys.argv or "--qa-briefs-run" in sys.argv)
        initial_page = "fusion.html" if preview else "briefs.html" if briefs_mode else "lab.html"
        window = janela_desktop(webview.create_window("CAIN Studio · Ateliê R17" if preview else "CAIN Studio" + (" - criatividade útil R5" if briefs_mode else ""), f"http://127.0.0.1:{server.server_port}/{initial_page}" if isolated else URL, width=1400, height=900, min_size=(850,600)))
        errors = []
        def verify():
            try:
                if not window.events.loaded.wait(30):
                    raise RuntimeError("Timeout da interface")
                if isolated:
                    import time
                    for _ in range(30):
                        try:
                            if window.evaluate_js("!!window.Autotelic && !!document.getElementById('step')"):
                                break
                        except Exception:
                            pass
                        time.sleep(1)
                    else:
                        raise RuntimeError("Recursos da interface QA nao carregados")
                script = """(() => {
                  if (!window.Autotelic || !document.getElementById('step')) throw Error('interface incompleta');
                  const canvas=document.getElementById('world');
                  paint();
                  const center=canvas.getContext('2d').getImageData(Math.floor(canvas.width/2),Math.floor(canvas.height/2),1,1).data;
                  if(canvas.width<100||canvas.height<100||center[1]<180||center[2]<180||center[3]!==255) throw Error('CAIN central invisível');
                  const initialImage=canvas.toDataURL('image/png');
                  const raw = localStorage.getItem('cain-autotelic-v1');
                  const first = document.querySelector('#metrics .metric strong');
                  if (!first) throw Error('métricas ausentes');
                  const initialCycle = Number(first.textContent);
                  if (REOPEN) {
                    if (!raw || Autotelic.restore(JSON.parse(raw)).cycle !== initialCycle) throw Error('estado não restaurado na tela');
                    return {ok:true,raw,initialCycle,paused:document.getElementById('status').textContent==='PAUSADO'};
                  }
                  if (initialCycle !== 0) throw Error('perfil de teste não está vazio');
                  for(let i=0;i<50;i++) document.getElementById('step').click();
                  if (!document.getElementById('batch100') || !document.getElementById('capture')) throw Error('controles de observação ausentes');
                  if(!document.getElementById('actionDetail').textContent.includes('#50')) throw Error('última ação não exibida');
                  document.getElementById('yes').click();
                  document.getElementById('no').click();
                  const g=document.getElementById('gravity');g.value='3';g.dispatchEvent(new Event('input'));
                  const saved=localStorage.getItem('cain-autotelic-v1'),state=Autotelic.restore(JSON.parse(saved));
                  if(state.cycle!==50 || state.feedback.length!==2 || state.world.gravity!==3 || !Autotelic.check(state)) throw Error('sessão de teste inválida');
                  paint();
                  const pixel=canvas.getContext('2d').getImageData(Math.floor(canvas.width/2),Math.floor(canvas.height/2),1,1).data;
                  if(pixel[1]<180||pixel[2]<180||pixel[3]!==255)throw Error('CAIN desapareceu durante o teste');
                  return {ok:true,raw:saved,cycle:state.cycle,objects:state.objects.length,feedback:state.feedback.length,gravity:state.world.gravity,observationPanel:true,cainVisible:true,title:document.title,header:document.querySelector("header").innerText,initialImage,finalImage:canvas.toDataURL('image/png')};
                })()""".replace("REOPEN", "true" if reopen else "false")
                result = window.evaluate_js(script)
                if not result or not result.get("ok") or not isinstance(result.get("raw"), str):
                    raise RuntimeError("Teste JS sem confirmação")
                digest = hashlib.sha256(result.pop("raw").encode("utf-8")).hexdigest()
                if reopen:
                    original = json.loads((DATA / "gui-test.json").read_text(encoding="utf-8"))
                    if digest != original["sha256"] or result["initialCycle"] != original["cycle"] or not result["paused"]:
                        raise RuntimeError("Sessão alterada após reiniciar")
                    result["sha256"] = digest
                    result["exactMatch"] = True
                    (DATA / "persistence-test.json").write_text(json.dumps(result), encoding="utf-8")
                else:
                    for key, filename in (("initialImage", "cain-windows-inicial.png"), ("finalImage", "cain-windows-50.png")):
                        data = result.pop(key)
                        if not data.startswith("data:image/png;base64,"):
                            raise RuntimeError("Captura Windows inválida")
                        pixels = base64.b64decode(data.split(",", 1)[1], validate=True)
                        if not pixels.startswith(b"\x89PNG\r\n\x1a\n") or len(pixels) < 1000:
                            raise RuntimeError("PNG Windows inválido")
                        (DATA / filename).write_bytes(pixels)
                    result["sha256"] = digest
                    (DATA / "gui-test.json").write_text(json.dumps(result), encoding="utf-8")
            except Exception as exc:
                errors.append(str(exc))
            finally:
                window.destroy()
        options = {"private_mode": False, "storage_path": str(DATA)}
        if sys.platform == "win32":
            options["gui"] = "edgechromium"
        if gui_test:
            options["storage_path"] = str(DATA / "test-profile")
            webview.start(verify, **options)
            if errors:
                raise RuntimeError("; ".join(errors))
        elif briefs_mode and not preview:
            def verify_briefs():
                import time
                try:
                    for _ in range(80):
                        time.sleep(.25)
                        try:
                            if window.evaluate_js("!!window.CAIN_CREATIVE && !!document.getElementById('run')"):break
                        except Exception:pass
                    else:raise RuntimeError("Bancada criativa nao carregou")
                    rows=[]
                    for idx in (0,3,6):
                        window.evaluate_js("(()=>{const x=document.getElementById('preset');x.value="+str(idx)+";x.dispatchEvent(new Event('change'));document.getElementById('run').click()})()")
                        for _ in range(100):
                            time.sleep(.15)
                            result=window.evaluate_js("(()=>({status:document.getElementById('status').textContent,domain:JSON.parse(document.getElementById('brief').value).domain,choices:document.querySelectorAll('#choices button').length,svg:!!document.querySelector('#preview svg')}))()")
                            if isinstance(result,dict) and result.get("status","").startswith("Concluído"):break
                        else:raise RuntimeError("Bancada nao concluiu")
                        if not result["svg"] or result["choices"]<1:raise RuntimeError("Sem alternativa util")
                        rows.append(result)
                    raw=window.evaluate_js("localStorage.getItem('cain-studio-useful-brief-r5')")
                    mem=json.loads(raw)
                    proof={"ok":True,"domains":rows,"unique_runs":len(mem["runs"]),"memory_sha256":hashlib.sha256(raw.encode("utf-8")).hexdigest(),"scope":"QA isolated native UI, structured task prototypes"}
                    (DATA/"briefs-native-proof.json").write_text(json.dumps(proof,ensure_ascii=False),encoding="utf-8")
                except Exception as e:
                    errors.append(str(e));(DATA/"briefs-native-error.txt").write_text(str(e),encoding="utf-8")
                finally:
                    if "--qa-briefs-test" in sys.argv:window.destroy()
            if "--qa-briefs-test" in sys.argv:options["storage_path"]=str(DATA/"briefs-test-profile")
            webview.start(verify_briefs, **options)
            if errors:raise RuntimeError("; ".join(errors))
        elif isolated and "--qa-run" in sys.argv:
            def start_isolated():
                import time
                try:
                    for _ in range(30):
                        time.sleep(1)
                        try:
                            if window.evaluate_js("!!window.Autotelic && !!document.getElementById('run')"):
                                break
                        except Exception:
                            pass
                    else:
                        raise RuntimeError("Interface QA nao carregou")
                    info = window.evaluate_js("""(() => {
                      const b=document.getElementById('run');b.click();
                      return {title:document.title,status:document.getElementById('status').textContent,profile:"isolado"};
                    })()""")
                    (DATA / "qa-running.json").write_text(json.dumps(info,ensure_ascii=False),encoding="utf-8")
                    # Keep a truthful read-only heartbeat while the real native UI is alive.
                    while True:
                        time.sleep(5)
                        live=window.evaluate_js("""(() => ({title:document.title,status:document.getElementById('status').textContent,cycle:Number(document.querySelector('#metrics .metric strong').textContent)}))()""")
                        if not isinstance(live,dict):
                            break
                        live["utc"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
                        tmp=DATA/"qa-heartbeat.tmp";tmp.write_text(json.dumps(live,ensure_ascii=False),encoding="utf-8")
                        os.replace(tmp,DATA/"qa-heartbeat.json")
                except Exception as exc:
                    (DATA / "qa-running-error.txt").write_text(str(exc),encoding="utf-8")
            webview.start(start_isolated, **options)
        elif preview:
            def await_interface():
                if not window.events.loaded.wait(25) and not window.events.closed.is_set():
                    (DATA / "webview-timeout.txt").write_text("Sem resposta do WebView2 em 25 s",encoding="utf8")
                    os.startfile(str(offline_copy()))
                    window.destroy()
            webview.start(await_interface, **options)
        else:
            webview.start(**options)
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    preview_start = len(sys.argv) == 1
    try:
        main()
    except Exception:
        message = traceback.format_exc()
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "erro-inicializacao.txt").write_text(message, encoding="utf-8")
        if sys.platform == "win32" and preview_start and offline_copy().is_file():
            os.startfile(str(offline_copy()))
            sys.exit(0)
        if sys.platform == "win32" and not any(x in sys.argv for x in ("--self-test", "--gui-test", "--gui-reopen")):
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "Falha ao iniciar CAIN. Consulte " + str(DATA / "erro-inicializacao.txt"), "CAIN Studio", 16)
        sys.exit(1)
