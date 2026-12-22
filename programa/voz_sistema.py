"""Windows OneCore PT-BR, opt-in and separate from cloned voice catalogs."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import wave
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from flask import jsonify, request, send_file

VOICES={"daniel-pt-br":"Microsoft Daniel","maria-pt-br":"Microsoft Maria"}
_LOCK=threading.Lock()
_LIMIT=320
_WORKER=Path(__file__).resolve().with_name("voz_sistema_worker.ps1")
_POWERSHELL=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"

def _worker(*args):
    if sys.platform!="win32" or not _POWERSHELL.is_file() or not _WORKER.is_file():
        raise RuntimeError("OneCore não está disponível nesta versão.")
    proc=subprocess.run([str(_POWERSHELL),"-NoProfile","-NonInteractive","-File",str(_WORKER),*args],
         cwd=str(_WORKER.parent),capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise RuntimeError("O serviço de voz do Windows não respondeu.")
    return proc.stdout.splitlines()

def catalog():
    found={tuple(line.strip().split("|")[:2]) for line in _worker("-Listar")}
    return [{"id":ident,"nome":name,"idioma":"pt-BR","origem":"Microsoft OneCore local"}
            for ident,name in VOICES.items() if (name,"pt-BR") in found]

def _validate(data):
    if not isinstance(data,dict) or set(data)!={"voz","texto","confirmado"} or data["confirmado"] is not True:
        raise ValueError("Confirme a síntese local.")
    key,text=data["voz"],data["texto"]
    if not isinstance(key,str) or key not in VOICES:
        raise ValueError("Selecione Daniel ou Maria, referências de vozes sintéticas do Windows.")
    if not isinstance(text,str) or not text.strip() or len(text)>_LIMIT or any(
        (ord(x)<32 and x not in "\t\n\r") or 0xd800<=ord(x)<=0xdfff or ord(x) in (0xfffe,0xffff) for x in text
    ):
        raise ValueError("Escreva texto simples de 1 a 320 caracteres.")
    return key,text.strip()

def render(key,text):
    if key not in {v["id"] for v in catalog()}:
        raise LookupError("A voz escolhida não está registrada no Windows; nenhuma troca automática.")
    import motor_voz as mv
    with tempfile.TemporaryDirectory(prefix="orfeu-onecore-") as folder:
        tmp=Path(folder)
        raw,out,plan=tmp/"entrada.wav",tmp/"saida.wav",tmp/"plano.json"
        ssml=("<speak version='1.0' xml:lang='pt-BR' xmlns='http://www.w3.org/2001/10/synthesis'>"
              "<voice name='"+VOICES[key]+"'>"+escape(text)+"</voice></speak>")
        plan.write_text(json.dumps([{"ssml":ssml,"saida":str(raw)}]),encoding="utf-8")
        if "OK|1" not in _worker("-Lote",str(plan)) or not raw.is_file():
            raise RuntimeError("A voz local não gerou áudio.")
        warnings=[]
        mv.aplicar_efeitos(str(raw),str(out),ambiente="Nenhum",volume=80,forcar_padrao=True,log=warnings.append)
        if warnings or not out.is_file() or out.stat().st_size>8_000_000:
            raise RuntimeError("O tratamento de áudio do ORFEU não produziu um WAV válido.")
        with wave.open(str(out),"rb") as f:
            if (f.getframerate(),f.getnchannels(),f.getsampwidth())!=(22050,1,2) or f.getnframes()<=0:
                raise RuntimeError("O WAV está fora do padrão esperado.")
        return out.read_bytes()

def register(app):
    def loopback():
        return request.remote_addr in {"127.0.0.1","::1"} and (
            request.host.split(":",1)[0] in {"127.0.0.1","localhost"} or request.host.startswith("[::1]"))
    @app.get("/api/voz_sistema/catalogo")
    def voz_sistema_catalogo():
        if not loopback():
            return jsonify(erro="Disponível somente no ORFEU local."),403
        try:
            voices=catalog()
            return jsonify(voz_sistema=bool(voices), vozes=voices, offline=True, armazenamento=False)
        except (OSError,RuntimeError,subprocess.TimeoutExpired):
            return jsonify(voz_sistema=False, vozes=[], offline=True, armazenamento=False, erro="OneCore PT-BR indisponível.")

    @app.post("/api/voz_sistema/sintetizar")
    def voz_sistema_sintetizar():
        if not loopback() or request.headers.get("X-Orfeu-Voz-Sistema")!="1" or (
            request.headers.get("Origin") and request.headers["Origin"].rstrip("/")!=request.host_url.rstrip("/")):
            return jsonify(erro="Confirme no painel local do ORFEU."),403
        if not request.is_json or not request.content_length or request.content_length>6144:
            return jsonify(erro="Envie texto simples no formato esperado."),400
        try:
            key,text=_validate(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify(erro=str(exc)),400
        if not _LOCK.acquire(blocking=False):
            return jsonify(erro="Uma síntese local está em andamento."),429
        try:
            wav=render(key,text)
            res=send_file(BytesIO(wav),mimetype="audio/wav",download_name=key+".wav",max_age=0)
            res.headers["Cache-Control"]="no-store"
            res.headers["X-Orfeu-Origem"]="Microsoft OneCore local + ORFEU"
            return res
        except LookupError as exc:
            return jsonify(erro=str(exc)),409
        except (FileNotFoundError,RuntimeError,wave.Error,subprocess.TimeoutExpired,EOFError):
            return jsonify(erro="Não foi possível gerar a fala no sistema local."),503
        finally:
            _LOCK.release()
