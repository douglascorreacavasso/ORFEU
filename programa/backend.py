# -*- coding: utf-8 -*-
"""
ORFEU - backend
Servidor local que junta tudo num produto so:
  - LOCUCAO: le textos (propaganda/narracao) com voz humana (motor proprio Piper/XTTS).
  - MUSICA: gera musica via ACE-Step (motor local, aberto pelo MEGA_ESTUDIO / API).
  - STEMS: extrai faixas (voz/bateria/baixo/outros) de qualquer musica (Demucs).
  - MIXAGEM: mesa multifaixa - junta musica + locucao + sons, com volume por faixa.
  - ORACULO: modo aleatorio que sorteia estilo/BPM/tom/instrumentos.
Roda 100% local. Detecta GPU sozinho (ver motor_voz).
"""

import os
import urllib.parse
import json
import urllib.error
import urllib.request
import time
import random
import subprocess
import tempfile
import threading
import sqlite3
import functools

from flask import Flask, request, jsonify, send_from_directory, Response

import motor_voz as MV
import mix_profissional as MIXPRO
import stems_profissionais as STEMPRO
import aprendizado as AP
import biblioteca as BIB
import vozes as VZ
import motores as MOT
import config as CFG
import projetos as PRJ
import reparo as REP

# ----- Modulos da v8 (camada de inteligencia). Import tolerante: se um deles
# faltar por algum motivo, o ORFEU continua subindo e os endpoints daquele
# modulo respondem um erro claro, em vez de derrubar o app inteiro.
try:
    import dna_sonoro as DNA
except Exception as _e:
    DNA = None
try:
    import aprender as APR
except Exception as _e:
    APR = None
try:
    import tags_musicais as TAGS
except Exception as _e:
    TAGS = None
try:
    import memoria_vetorial as MEM
except Exception as _e:
    MEM = None
try:
    import fila as FILA
except Exception as _e:
    FILA = None
try:
    import cache as CACHE
except Exception as _e:
    CACHE = None
try:
    import audio_brain as BRAIN
except Exception as _e:
    BRAIN = None
try:
    import motor_limpa as LIMPA
except Exception as _e:
    LIMPA = None
try:
    import motor_afina as AFINA
except Exception as _e:
    AFINA = None
try:
    import motor_video as VIDEO
except Exception as _e:
    VIDEO = None

REP.reparo_silencioso()  # auto-repara pastas/dados quebrados ao iniciar

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import root_for
from mining_storage import generated as generated_mining
DATA_ROOT = str(root_for(APP_DIR))
WEB_DIR = os.path.join(APP_DIR, "web")
OUT_DIR = os.path.join(DATA_ROOT, "gerados")
UP_DIR = os.path.join(DATA_ROOT, "uploads")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(UP_DIR, exist_ok=True)


# A aba Motores consulta MOT.listar() sob demanda; não inicia varredura global ao abrir.
import orfeu_gep as GEP   # 15/11/2026: experiencia de uso gravada no grafo (contrato GEP V1)


def log(msg):
    """10/11/2026: a rota de musica chamava log() sem existir (NameError
    escondia o erro real). Escreve no console e no orfeu_log.txt."""
    print(msg)
    try:
        with open(os.path.join(DATA_ROOT, "orfeu_log.txt"), "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass

# Onde o motor de musica ACE-Step responde quando estiver aberto (API server).
ACE_STEP_URL = os.environ.get("ACE_STEP_URL", "http://127.0.0.1:8001")


def _acha_ace_dir():
    """Acha a pasta do ACE-Step-1.5 (10/11/2026: o motor ficou na pasta do
    ORFEU V7, e o V8 procurava so em ./motores). Ordem: variavel ORFEU_ACE_DIR,
    ./motores do proprio app, e a pasta irma 'ORFEU V7'."""
    candidatos = [
        os.environ.get("ORFEU_ACE_DIR", ""),
        os.path.join(APP_DIR, "motores", "ACE-Step-1.5"),
        os.path.join(os.path.dirname(os.path.dirname(APP_DIR)),
                     "ORFEU V7", "ORFEU", "motores", "ACE-Step-1.5"),
    ]
    for c in candidatos:
        if c:
            c=os.path.abspath(os.path.join(APP_DIR,os.path.expanduser(os.path.expandvars(c))))
            if os.path.exists(os.path.join(c,"pyproject.toml")):return c
    return candidatos[1]


ACE_DIR = _acha_ace_dir()
# Onde ficam os pesos do ACE-Step (GBs). Fica no E: para nao lotar o D:.
from portabilidade import path_for, ace_command
ACE_CHECKPOINTS = path_for("ACESTEP_CHECKPOINTS_DIR", os.path.join(ACE_DIR,"checkpoints"), r"E:\MODELOS_AI\ACE-Step-1.5")

GENEROS = ["trap", "pop", "rock", "gospel", "funk", "sertanejo", "lofi", "cinematic",
           "synthwave", "reggae", "drum and bass", "bossa nova", "phonk", "orchestral"]
CLIMAS = ["epico", "melancolico", "energetico", "sombrio", "sonhador", "agressivo",
          "romantico", "hipnotico", "nostalgico"]
INSTRUMENTOS = ["808 graves", "guitarra distorcida", "piano", "cordas", "sintetizador",
                "coral", "flauta", "orgao", "violao", "bateria pesada"]
TONS = ["C", "G", "D", "A", "E", "Am", "Em", "Dm", "F", "Bb"]

app = Flask(__name__, static_folder=None)


# ------------------------------------------------------ DIRETRIZ DE ERROS
# Qualquer excecao nao tratada em QUALQUER rota vira um JSON limpo com
# mensagem em portugues, em vez de um 500 cru que trava o front. O front
# ja sabe ler {"erro": ...}. Isso protege as 60+ rotas de uma vez.
@app.errorhandler(Exception)
def _erro_global(e):
    import traceback
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        # 404, 405 etc: mantem o codigo certo, mas em JSON
        return jsonify({"erro": e.description, "codigo": e.code}), e.code
    # erro inesperado: loga no console (aparece no terminal) e devolve msg amigavel
    traceback.print_exc()
    msg = str(e) or e.__class__.__name__
    return jsonify({"erro": "Algo falhou no servidor: {}".format(msg),
                    "tipo": e.__class__.__name__}), 500


# ------------------------------------------------------- paginas
@app.route("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/web/<path:f>")
def web(f):
    return send_from_directory(WEB_DIR, f)


@app.route("/gerados/<path:f>")
def gerados(f):
    try:
        p=generated_mining(DATA_ROOT,f)
        if p.is_file():return send_from_directory(str(p.parent),p.name)
    except ValueError:pass
    return jsonify({"erro":"Arquivo nao encontrado."}),404


@app.route("/api/baixar")
def baixar():
    """Forca o download de um arquivo de /gerados com Content-Disposition:
    attachment (funciona no webview embutido). Parametros opcionais:
      ?fmt=mp3|flac|ogg|wav  -> converte com FFmpeg
      ?bitrate=320           -> qualidade do MP3 (kbps: 128/192/256/320)
      ?nome=minha_voz        -> renomeia o arquivo baixado
      ?norm=1                -> normaliza o volume (loudnorm) p/ uso pro
    para o usuario usar o audio/clone em outros programas."""
    rel = request.args.get("url", "")
    fmt = (request.args.get("fmt") or "").lower().strip()
    bitrate = (request.args.get("bitrate") or "").strip()
    nome_custom = (request.args.get("nome") or "").strip()
    norm = request.args.get("norm") in ("1", "true", "sim")
    nome = os.path.basename(rel)
    try:
        p=generated_mining(DATA_ROOT,rel.replace('/gerados/','').lstrip('/'))
        if not p.is_file():raise ValueError('not file')
        caminho,nome=str(p),p.name
    except ValueError:return jsonify({"erro":"Arquivo nao encontrado."}),404
    precisa_converter = fmt in ("mp3", "flac", "ogg", "wav") and (
        not nome.lower().endswith("." + fmt) or norm or bitrate)
    if precisa_converter:
        try:
            import subprocess
            base = os.path.splitext(nome)[0]
            sufixo = ("_norm" if norm else "") + ("_" + bitrate + "k" if bitrate and fmt == "mp3" else "")
            saida_nome = "{}{}.{}".format(base, sufixo, fmt)
            saida = os.path.join(OUT_DIR, saida_nome)
            ff = MV._ffmpeg()
            if fmt == "mp3":
                br = bitrate if bitrate in ("128", "192", "256", "320") else "256"
                cod = ["-c:a", "libmp3lame", "-b:a", br + "k"]
            elif fmt == "flac":
                cod = ["-c:a", "flac"]
            elif fmt == "ogg":
                cod = ["-c:a", "libvorbis", "-q:a", "6"]
            else:
                cod = ["-c:a", "pcm_s16le"]
            filtros = ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"] if norm else []
            subprocess.run([ff, "-y", "-i", caminho] + filtros + cod + [saida],
                           capture_output=True, timeout=180)
            if os.path.exists(saida):
                caminho, nome = saida, saida_nome
        except Exception as e:
            log("conversao de formato falhou (enviando original): " + repr(e))
    # nome customizado pelo usuario (mantem a extensao real)
    if nome_custom:
        ext = os.path.splitext(nome)[1]
        seguro = "".join(c for c in nome_custom if c.isalnum() or c in " -_").strip() or "audio"
        nome = seguro + ext
    return send_from_directory(os.path.dirname(caminho), os.path.basename(caminho),
                               as_attachment=True, download_name=nome)


@app.route("/api/info_audio")
def info_audio():
    """Devolve duracao, tamanho e formato de um audio, para a barra de
    download mostrar antes de baixar."""
    rel = request.args.get("url", "")
    caminho = _resolver_local(rel)
    if not caminho or not os.path.exists(caminho):
        return jsonify({"erro": "Audio nao encontrado."}), 404
    try:
        tamanho = os.path.getsize(caminho)
        dur = 0.0
        try:
            import soundfile as sf
            info = sf.info(caminho)
            dur = float(info.frames) / info.samplerate if info.samplerate else 0.0
        except Exception:
            try:
                import librosa
                dur = float(librosa.get_duration(path=caminho))
            except Exception:
                pass
        return jsonify({"duracao": round(dur, 2),
                        "tamanho_mb": round(tamanho / 1048576, 2),
                        "formato": os.path.splitext(caminho)[1].lstrip(".").upper(),
                        "nome": os.path.basename(caminho)})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/api/picos")
def picos():
    """Le a forma de onda REAL de um audio e devolve N picos (amplitude
    0..1) para o front desenhar a waveform verdadeira, nao ilustrativa.
    Tambem devolve a duracao em segundos para a barra de progresso."""
    rel = request.args.get("url", "")
    n = int(request.args.get("n", 96))
    n = max(16, min(400, n))
    caminho = _resolver_local(rel)
    if not caminho or not os.path.exists(caminho):
        return jsonify({"erro": "Audio nao encontrado."}), 404
    try:
        import numpy as np
        try:
            import soundfile as sf
            y, sr = sf.read(caminho, always_2d=False)
            if getattr(y, "ndim", 1) > 1:
                y = y.mean(axis=1)  # mono
        except Exception:
            import librosa
            y, sr = librosa.load(caminho, sr=None, mono=True)
        y = np.asarray(y, dtype="float32")
        dur = float(len(y) / sr) if sr else 0.0
        if len(y) == 0:
            return jsonify({"picos": [0] * n, "duracao": 0})
        # divide em N janelas e pega o pico (RMS) de cada uma
        tam = max(1, len(y) // n)
        picos = []
        for i in range(n):
            seg = y[i * tam:(i + 1) * tam]
            if len(seg) == 0:
                picos.append(0.0)
            else:
                picos.append(float(np.sqrt(np.mean(seg ** 2))))
        mx = max(picos) or 1.0
        picos = [round(p / mx, 3) for p in picos]  # normaliza 0..1
        return jsonify({"picos": picos, "duracao": round(dur, 2)})
    except Exception as e:
        return jsonify({"erro": "Nao consegui ler a onda: {}".format(e)}), 500


@app.route("/api/status")
def status():
    return jsonify({
        "dispositivo": MV.info_dispositivo(),
        "gpu": MV.tem_cuda(),
        "clonagem": MV.clonagem_disponivel(),
        "musica_online": _ace_vivo(),
        "vozes": [v["nome"] for v in MV.VOZES_PRONTAS],
        "vozes_criadas": list(VZ.listar().keys()),
        "ambiencias": list(MV.AMBIENCIAS.keys()),
        "acabamentos": list(MV.ACABAMENTOS.keys()),
    })


# ----------------------------------------------------------------- LOCUCAO
@app.route("/api/locucao", methods=["POST"])
def locucao():
    d = request.json or {}
    texto = AP.aplicar_pronuncia((d.get("texto") or "").strip())
    if not texto:
        return jsonify({"erro": "Escreva um texto."}), 400
    idx = _int(d.get("voz_idx", 0), 0)
    if not (0 <= idx < len(MV.VOZES_PRONTAS)):
        idx = 0
    chave = MV.VOZES_PRONTAS[idx]["chave"]
    aviso = ""
    # 10/11/2026 (auditoria): voz em ingles lendo texto em portugues sai
    # ininteligivel (Whisper entendia menos da metade). Troca pela voz pt e avisa.
    if (d.get("motor") or "piper") == "piper" and chave.startswith("en_") and _idioma_letra(texto) == "pt":
        aviso = "Texto em portugues com voz inglesa fica ininteligivel: usei a voz Faber (pt)."
        idx, chave = 0, MV.VOZES_PRONTAS[0]["chave"]
    nome = "locucao_{}_{}.mp3".format(int(time.time() * 1000), random.randint(100, 999))
    destino = os.path.join(OUT_DIR, nome)
    motor = d.get("motor", "piper")
    try:
        if motor == "xtts" and (not MV.clonagem_disponivel() or not MV.xtts_modelo_local()):
            # Locução (não clonagem): só trocar se houver Piper local em português,
            # idioma padrão desta rota XTTS. Nunca baixar para fazer o fallback.
            preferida = "pt_BR-faber-medium"
            alternativa = preferida if MV.voz_instalada(preferida) else MV.voz_piper_alternativa(preferida)
            if alternativa:
                chave, motor = alternativa, "piper"
                aviso = "XTTS ausente localmente; usei a voz Piper " + chave + "."
        if motor == "piper" and not MV.voz_instalada(chave):
            alternativa = MV.voz_piper_alternativa(chave)
            if alternativa:
                aviso = (aviso + " " if aviso else "") + "Modelo ausente; usei a voz " + alternativa + "."
                chave = alternativa
        if motor == "xtts":
            # locucao de ALTA QUALIDADE (pronuncia portugues correta, ex.: "molhadas")
            if not MV.clonagem_disponivel():
                return jsonify({"erro": "O XTTS nao esta instalado (aba Motores IA)."}), 503
            MV.gerar_locucao_xtts(texto, destino, speaker=d.get("xtts_voz") or MV.VOZ_XTTS_FEMININA,
                                  tom=int(d.get("tom", 0)), energia=int(d.get("energia", 55)),
                                  volume=int(d.get("volume", 100)),
                                  ambiente=d.get("ambiente", "Nenhum"),
                                  velocidade=_int(d.get("veloc", 50), 50), log=print)
        else:
            MV.gerar(texto, destino, chave,
                     tom=int(d.get("tom", 0)), energia=int(d.get("energia", 55)),
                     velocidade=int(d.get("veloc", 50)), volume=int(d.get("volume", 100)),
                     expressividade=int(d.get("expr", 50)),
                     ambiente=d.get("ambiente", "Nenhum"), log=print)
        # aplica uma VOZ CRIADA (do laboratorio) por cima, se escolhida
        vc = d.get("voz_criada")
        params = VZ.obter(vc) if vc else None
        if params:
            proc = os.path.join(OUT_DIR, "loc_vc_" + nome)
            MV.processar(destino, proc, params, log=print)
            destino, nome = proc, os.path.basename(proc)
        # APLICA O GOSTO APRENDIDO (sonoridade/EQ/reverb que voce curtiu com 👍)
        if d.get("aplicar_gosto") and APR:
            perfil = APR.perfil_aplicavel()
            if perfil:
                pg = os.path.join(OUT_DIR, "loc_gosto_" + nome)
                MV.processar(destino, pg, perfil, log=print)
                destino, nome = pg, os.path.basename(pg)
        # linha de intensidade (entonacao) desenhada pelo usuario
        pontos = d.get("intensidade")
        if pontos and len(pontos) >= 2:
            vals = [p[1] for p in pontos]
            if max(vals) - min(vals) > 6:  # so aplica se a curva realmente variar
                env = os.path.join(OUT_DIR, "loc_env_" + nome)
                MV.aplicar_envelope(destino, env, pontos, log=print)
                destino, nome = env, os.path.basename(env)
        BIB.add_som("Locucao", "/gerados/" + nome, tags=["locucao", "voz"], tipo="locucao")
        ep = GEP.registrar("locucao", texto, {"motor": motor, "voz": chave if motor != "xtts" else (d.get("xtts_voz") or MV.VOZ_XTTS_FEMININA),
                                              "ambiente": d.get("ambiente", "Nenhum"), "tom": _num(d.get("tom", 0), 0),
                                              "velocidade": _num(d.get("veloc", 50), 50), "energia": _num(d.get("energia", 55), 55)},
                           destino, log=log)
        resp = {"url": "/gerados/" + nome, "ep": ep}
        if aviso:
            resp["aviso"] = aviso
        return jsonify(resp)
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/api/dublagem", methods=["POST"])
def dublagem():
    """DUBLAGEM multi-voz: varias falas, cada uma com SUA voz, juntadas com pausa.
    Roda em background (XTTS pode demorar) — resultado via /api/motor_job_status."""
    d = request.json or {}
    falas = [f for f in (d.get("falas") or []) if (f.get("texto") or "").strip()]
    if not falas:
        return jsonify({"ok": False, "msg": "Adicione ao menos uma fala com texto."}), 400
    motor = d.get("motor", "xtts")
    if motor == "xtts" and not MV.clonagem_disponivel():
        motor = "piper"   # cai pro Piper se o XTTS nao estiver instalado
    gap = float(d.get("gap", 0.5))
    ambiente = d.get("ambiente", "Nenhum")
    nome = "dublagem_{}.mp3".format(_carimbo())
    destino = os.path.join(OUT_DIR, nome)

    def tarefa(log):
        try:
            MV.gerar_dublagem(falas, destino, gap=gap, ambiente=ambiente, motor=motor, log=log)
            url = "/gerados/" + nome
            BIB.add_som("Dublagem", url, tags=["dublagem", "voz"], tipo="voz")
            _job_estado["resultado"] = url
            log("PRONTO: " + url)
        except Exception as e:
            log("FALHOU: " + str(e))

    if not _job_run(tarefa):
        return jsonify({"ok": False, "msg": "Ja tem um trabalho rodando."}), 400
    return jsonify({"ok": True, "msg": "Gerando dublagem ({} falas)...".format(len(falas))})


# ----------------------------------------------------------------- MUSICA (ACE-Step)
def _ace_vivo():
    # "/" do ACE-Step devolve 404 (FastAPI), o que antes contava como desligado.
    try:
        urllib.request.urlopen(ACE_STEP_URL + "/health", timeout=1)
        return True
    except Exception:
        return False


def _ace_post(rota, corpo, timeout=30):
    req = urllib.request.Request(
        ACE_STEP_URL + rota, data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(resp.read().decode("utf-8"))


def _ace_post_multipart(rota, campos, arquivos, timeout=30):
    """O ACE-Step so aceita caminho de audio dentro da pasta TEMP dele (seguranca);
    para audio da biblioteca do ORFEU mandamos o arquivo por upload (src_audio)."""
    import uuid
    bd = uuid.uuid4().hex
    partes = []
    for k, v in campos.items():
        if v is None:
            continue
        if isinstance(v, bool):
            v = "true" if v else "false"
        partes.append("--{}\r\nContent-Disposition: form-data; name=\"{}\"\r\n\r\n{}\r\n"
                      .format(bd, k, v).encode("utf-8"))
    for k, cam in arquivos.items():
        with open(cam, "rb") as f:
            dados = f.read()
        partes.append("--{}\r\nContent-Disposition: form-data; name=\"{}\"; filename=\"{}\"\r\n"
                      "Content-Type: application/octet-stream\r\n\r\n"
                      .format(bd, k, os.path.basename(cam)).encode("utf-8") + dados + b"\r\n")
    partes.append("--{}--\r\n".format(bd).encode("utf-8"))
    req = urllib.request.Request(ACE_STEP_URL + rota, data=b"".join(partes),
                                 headers={"Content-Type": "multipart/form-data; boundary=" + bd})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _ace_gerar(corpo, timeout=900, passo=2.0):
    """Manda a tarefa ao ACE-Step, espera terminar e copia os audios para
    gerados/. Devolve {"url": primeiro, "urls": todos, "metas": ..., "task_id"}."""
    # 1o pedido carrega os modelos (lazy-load) antes de responder: espera longa
    src = corpo.pop("src_audio_path", None)
    ref = corpo.pop("reference_audio_path", None)   # 16/11 (V9): audio de referencia de estilo
    arquivos = {}
    if src:
        arquivos["src_audio"] = src
    if ref:
        arquivos["ref_audio"] = ref
    if arquivos:
        r = _ace_post_multipart("/release_task", corpo, arquivos, timeout=timeout)
    else:
        r = _ace_post("/release_task", corpo, timeout=timeout)
    if r.get("code") not in (200, None) or not isinstance(r.get("data"), dict):
        raise RuntimeError("release_task recusou: {}".format(str(r)[:200]))
    tid = r["data"]["task_id"]
    fim = time.time() + timeout
    item = None
    while time.time() < fim:
        q = _ace_post("/query_result", {"task_id_list": [tid]}, timeout=120)
        lista = q.get("data") or []
        item = lista[0] if lista else None
        st = item.get("status") if item else 0
        if st == 1:
            break
        if st == 2:
            raise RuntimeError("o motor falhou na geracao: {}".format(str(item)[:300]))
        time.sleep(passo)
    else:
        raise RuntimeError("tempo esgotado esperando o motor ({}s)".format(timeout))
    res = item.get("result") or "[]"
    if isinstance(res, str):
        res = json.loads(res)
    urls, metas = [], {}
    for k, r1 in enumerate(res if isinstance(res, list) else [res]):
        f = (r1 or {}).get("file") or ""
        if not f:
            continue
        metas = r1.get("metas") or metas
        src = f if f.startswith("http") else ACE_STEP_URL + f
        ext = os.path.splitext(f.split("path=")[-1])[1].split("&")[0].lower() or ".mp3"
        esperado = MIXPRO.FORMATOS.get(corpo.get("audio_format"))
        if esperado and esperado[0] in (".wav", ".flac"):
            ext = esperado[0]
        if ext not in (".wav", ".flac", ".mp3", ".ogg", ".opus", ".aac", ".m4a"):
            raise RuntimeError("Formato de áudio retornado não reconhecido.")
        nome = "musica_{}_{}{}".format(_carimbo(), k + 1, ext)
        fd, tmp = tempfile.mkstemp(dir=OUT_DIR, prefix=".ace-", suffix=ext)
        os.close(fd)
        try:
            import shutil
            with urllib.request.urlopen(src, timeout=120) as resp, open(tmp, "wb") as out:
                shutil.copyfileobj(resp, out)
            with open(tmp, "rb") as out:
                cab = out.read(12)
            if os.path.getsize(tmp) <= 44:
                raise RuntimeError("O motor devolveu áudio vazio.")
            if ext == ".flac" and not cab.startswith(b"fLaC"):
                raise RuntimeError("O motor não devolveu FLAC real.")
            if ext == ".wav" and not (cab[:4] in (b"RIFF", b"RF64") and cab[8:12] == b"WAVE"):
                raise RuntimeError("O motor não devolveu WAV real.")
            os.replace(tmp, os.path.join(OUT_DIR, nome))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        urls.append("/gerados/" + nome)
    return {"url": urls[0] if urls else None, "urls": urls, "metas": metas,
            "task_id": tid}



def _dur_segundos(txt, padrao=None):
    """Aceita '3:30', '40s', '10min', '210' ou vazio (= a IA decide)."""
    import re as _re
    t = (txt or "").strip().lower()
    if not t:
        return padrao
    m = _re.match(r"^(\d{1,2}):(\d{2})$", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = _re.match(r"^(\d+)\s*(s|seg|segundos)?$", t)
    if m and (m.group(2) or int(m.group(1)) > 30):
        return int(m.group(1))
    m = _re.match(r"^(\d+)\s*(m|min|minutos)$", t)
    if m:
        return int(m.group(1)) * 60
    return padrao


def _idioma_letra(letra):
    """Palpite simples pt x en pelas palavras mais comuns (sem modelo)."""
    import re as _re
    pal = _re.findall(r"[a-zà-ú']+", (letra or "").lower())
    if not pal:
        return ""
    pt = {"de", "que", "e", "o", "a", "os", "as", "um", "uma", "meu", "minha",
          "pra", "para", "nao", "não", "eu", "voce", "você", "no", "na", "do",
          "da", "em", "com", "se", "me", "te", "vai", "sou", "coração"}
    en = {"the", "and", "you", "my", "i", "me", "is", "are", "in", "of", "to",
          "love", "your", "it", "on", "we", "be", "for", "with", "this"}
    npt = sum(p in pt for p in pal) + sum(1 for p in pal if _re.search(r"[ãõçáéíóúâêô]", p))
    nen = sum(p in en for p in pal)
    if npt > nen:
        return "pt"
    if nen > npt:
        return "en"
    return ""


def _monta_prompt(d):
    """Junta estilo + negativos + instrumental num prompt limpo para o motor."""
    partes = []
    est = (d.get("estilo") or "").strip()
    if est:
        partes.append(est)
    if d.get("instrumental"):
        partes.append("instrumental, sem vocais")
    persona = (d.get("persona") or "").strip()
    if persona.startswith("clone:") or persona.startswith("criada:"):
        partes.append("voz do artista: " + persona.split(":", 1)[1])
    neg = (d.get("negativo") or "").strip()
    prompt = ", ".join(partes)
    return prompt, neg


@app.route("/api/musica", methods=["POST"])
def musica():
    """
    Compoe uma musica no motor ACE-Step.
    Aceita: estilo, letra, bpm, tom, duracao (livre), instrumental,
            criatividade, seed, persona (voz), negativo, versoes.
    """
    d = request.json or {}
    for _k in ("estilo", "letra", "prompt", "tom", "duracao", "idioma", "negativo", "persona"):
        if _k in d:
            d[_k] = _txt(d[_k])
    for _k, _p in (("bpm", 120), ("versoes", 1), ("criatividade", 50)):
        if _k in d:
            d[_k] = _int(d[_k], _p)
    estilo = (d.get("estilo") or "").strip()
    letra = (d.get("letra") or "").strip()
    # 10/11/2026: a tela do Compositor manda o texto da caixa como "prompt"
    # (letra OU descricao). Com [tags] ou varias linhas e letra; senao vira
    # descricao junto do estilo.
    txt = (d.get("prompt") or "").strip()
    if txt and not letra and txt != estilo:
        if "[" in txt or txt.count("\n") >= 1:
            letra = txt
        else:
            estilo = (estilo + ", " + txt) if estilo else txt
            d["estilo"] = estilo
    if not estilo and not letra:
        return jsonify({"erro": "Descreva a musica ou escreva a letra e o estilo."}), 400
    if not _ace_vivo():
        return jsonify({"erro": "O motor de musica nao esta ligado. Clique em "
                                "'Ligar motor' aqui em cima e aguarde "
                                "(na 1a vez ele baixa os modelos)."}), 503

    prompt, negativo = _monta_prompt(d)
    dur = _dur_segundos(d.get("duracao"), None)
    try:
        formato_audio, seed, compasso = MIXPRO.controles(d)
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400

    # Contrato real do ACE-Step 1.5 (docs/en/API.md): POST /release_task cria a
    # tarefa, POST /query_result consulta (status 0=rodando 1=ok 2=falhou) e
    # GET /v1/audio?path=... entrega o arquivo. Nao existe /generate.
    tom = (d.get("tom") or "").strip()
    corpo = {
        "prompt": prompt,
        # tags em portugues ([Refrão], [Verso]...) viram as que o motor entende
        "lyrics": "[Instrumental]" if (d.get("instrumental") and not letra) else (TAGS.traduzir_tags(letra) if TAGS else letra),
        "key_scale": tom,
        "guidance_scale": round(3.0 + (float(d.get("criatividade", 50)) / 100.0) * 12.0, 2),
        "batch_size": max(1, min(4, int(d.get("versoes", 1) or 1))),
        "audio_format": formato_audio,
        "thinking": bool(d.get("pensar", False)),
    }
    # BPM so quando o usuario escolhe (vazio = o motor decide; antes era 120 fixo)
    # 16/11 (V9): "+ Audio de referencia" da tela Criar -> o motor segue o clima/instrumentos dele
    ref_url = _txt(d.get("referencia")).strip()
    if ref_url:
        ref_cam = _resolver_local(ref_url)
        if ref_cam:
            corpo["reference_audio_path"] = ref_cam
    if d.get("bpm") not in (None, "", 0):
        corpo["bpm"] = max(30, min(300, _int(d.get("bpm"), 120)))
    # usa o LM que ja esta no disco (1.7B no E:) - sem isso o motor tenta o
    # 0.6B, que nao esta baixado
    for lm in ("acestep-5Hz-lm-1.7B", "acestep-5Hz-lm-0.6B"):
        if os.path.isdir(os.path.join(ACE_CHECKPOINTS, lm)):
            corpo["lm_model_path"] = lm
            corpo["lm_backend"] = "pt"   # vllm nao roda no Windows
            break
    if dur:
        corpo["audio_duration"] = max(10, min(600, dur))
    # 10/11/2026 (medido com Demucs): sem idioma o motor usa "en" e, sem
    # duracao, o LM sorteia 16-50s; com letra em portugues isso dava 0% de voz
    # em 4 de 6 versoes. Agora: idioma detectado na letra e duracao pela letra.
    idioma = (d.get("idioma") or "").strip() or _idioma_letra(letra)
    if idioma:
        corpo["vocal_language"] = idioma   # ex.: "pt", "en"
    if letra and not dur and not d.get("instrumental"):
        linhas = [l for l in letra.splitlines() if l.strip() and not l.strip().startswith("[")]
        dur = max(30, min(240, 12 + int(len(linhas) * 4.5)))
        corpo["audio_duration"] = dur
    if negativo:
        corpo["lm_negative_prompt"] = negativo
    if seed is not None:
        corpo["use_random_seed"] = False
        corpo["seed"] = seed
    # 25/11: OUSADIA e FIDELIDADE AO ESTILO (os "Weirdness" e "Style Influence" do Suno). O guidance_scale NAO age no
    # modelo turbo (doc do motor) - quem muda o resultado e o planejador (LM): temperatura = ousadia, cfg = fidelidade.
    if d.get("ousadia") not in (None, ""):
        ous = max(0.0, min(100.0, _num(d.get("ousadia"), 50))) / 100.0
        corpo["lm_temperature"] = round(0.55 + 0.75 * ous, 3)          # 0,55 (seguro) .. 1,30 (arriscado)
        corpo["lm_top_p"] = round(0.85 + 0.13 * ous, 3)
        if ous >= 0.7:
            corpo["infer_method"] = "sde"                                  # difusao estocastica: mais variacao
    if d.get("fidelidade_estilo") not in (None, ""):
        fid = max(0.0, min(100.0, _num(d.get("fidelidade_estilo"), 50))) / 100.0
        corpo["lm_cfg_scale"] = round(1.2 + 3.8 * fid, 3)               # 1,2 (solto) .. 5,0 (a risca)
    # 16/11 (V9): REGRAS DO ESTILO lidas do GRAFO (catalogo + o que os exemplos confirmaram):
    # "forro" ja sai com BPM, compasso, instrumentos e voz de forro. O que o usuario escolheu manda.
    regra_estilo = None
    try:
        import estilos_grafo as EG
        eid = EG.achar(estilo.split(",")[0]) or EG.achar(estilo)
        if eid and not d.get("sem_regras"):
            regra_estilo = EG.para_pedido(eid)
    except Exception as e:
        log("regras do estilo (grafo): " + repr(e))
    if regra_estilo:
        if "bpm" not in corpo:
            lo, hi = regra_estilo["bpm_faixa"]
            corpo["bpm"] = int(round(random.uniform(lo + (hi - lo) * 0.2, hi - (hi - lo) * 0.2)))
        corpo["time_signature"] = str(regra_estilo["compasso"])
        extra = regra_estilo.get("legenda_en") or regra_estilo["legenda"]
        corpo["prompt"] = (corpo["prompt"] + ", " + extra) if corpo["prompt"] else extra

    if compasso:
        corpo["time_signature"] = compasso
    try:
        dados = _ace_gerar(corpo, timeout=900)
    except urllib.error.HTTPError as e:
        detalhe = ""
        try:
            detalhe = e.read().decode("utf-8")[:200]
        except Exception:
            pass
        log("musica HTTP {}: {}".format(e.code, detalhe))
        return jsonify({"erro": "O motor recusou o pedido (HTTP {}). {}".format(e.code, detalhe)}), 502
    except Exception as e:  # inclui RuntimeError de _ace_gerar
        log("musica erro: " + repr(e))
        return jsonify({"erro": "Falha ao falar com o motor de musica: {}".format(e)}), 502

    # _ace_gerar ja copiou os audios para gerados/ (uma entrada por versao)
    if isinstance(dados, dict) and dados.get("urls"):
        for i, u in enumerate(dados["urls"]):
            BIB.add_som("Musica: " + (estilo[:28] or "sem titulo")
                        + (" v{}".format(i + 1) if len(dados["urls"]) > 1 else ""),
                        u, tags=["musica", "gerada"], tipo="musica", source_metadata={"letra": letra})
        ep = GEP.registrar("compor", (letra or estilo)[:600], {"bpm": corpo.get("bpm"), "tom": corpo.get("key_scale") or "",
                                                               "ousadia": _num(d.get("ousadia"), 50), "fidelidade_estilo": _num(d.get("fidelidade_estilo"), 50),
                                                               "duracao": corpo.get("audio_duration"), "versoes": corpo.get("batch_size"),
                                                               "idioma": corpo.get("vocal_language") or "", "instrumental": bool(d.get("instrumental"))},
                           _resolver_local(dados["url"]), conceitos=GEP._palavras_estilo(estilo), log=log,
                           nos_extra=["orfeu:estilo_" + regra_estilo["estilo"]] if regra_estilo else ())
        titulo = _titulo_de(letra, estilo)
        capas = _capas_para(dados["urls"], titulo, estilo)
        return jsonify({"url": dados["url"], "urls": dados["urls"], "bruto": dados, "ep": ep, "titulo": titulo, "capas": capas,
                        "regras_estilo": regra_estilo, "bpm": corpo.get("bpm"),
                        "formato_solicitado": formato_audio, "seed_solicitada": seed, "compasso_solicitado": compasso})
    # o motor pode devolver caminho, url ou base64 - tratamos os casos
    url_final = None
    for chave in ("url", "audio_url", "path", "audio_path", "file"):
        if isinstance(dados, dict) and dados.get(chave):
            valor = str(dados[chave])
            if valor.startswith("http"):
                url_final = valor
            elif os.path.exists(valor):
                nome = "musica_{}{}".format(int(time.time()), os.path.splitext(valor)[1] or ".wav")
                import shutil
                shutil.copy(valor, os.path.join(OUT_DIR, nome))
                url_final = "/gerados/" + nome
            break
    if url_final:
        BIB.add_som("Musica: " + (estilo[:28] or "sem titulo"), url_final,
                    tags=["musica", "gerada"], tipo="musica", source_metadata={"letra": letra})
        return jsonify({"url": url_final, "bruto": dados})
    return jsonify({"erro": "O motor respondeu mas nao devolveu audio. "
                            "Resposta: {}".format(str(dados)[:200])}), 502


@app.route("/api/oraculo")
def oraculo():
    g = random.choice(GENEROS)
    c = random.choice(CLIMAS)
    insts = random.sample(INSTRUMENTOS, k=random.randint(2, 3))
    return jsonify({"estilo": "{}, {}, com {}".format(g, c, " e ".join(insts)),
                    "bpm": random.choice([70, 90, 100, 110, 120, 128, 140, 160]),
                    "tom": random.choice(TONS)})


# ------------------------------------------- EDICAO CIRURGICA (estilo Udio)
# 10/11/2026: o ACE-Step turbo faz "repaint" (regera so um trecho, o resto
# fica identico) e "cover" (recria um audio com outro estilo, mantendo a
# estrutura). Mesmo fluxo release_task/query_result da composicao.
def _ace_edicao(d, task_type):
    if not _ace_vivo():
        return jsonify({"erro": "O motor de musica nao esta ligado. Clique em 'Ligar motor'."}), 503
    src = _resolver_local(d.get("url", ""))
    if not src or not os.path.exists(src):
        return jsonify({"erro": "Escolha uma musica da biblioteca."}), 400
    estilo = _txt(d.get("estilo")).strip()
    letra = _txt(d.get("letra")).strip()
    try:
        formato_audio = MIXPRO.formato(d.get("formato", "mp3"))
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    corpo = {"task_type": task_type, "src_audio_path": os.path.abspath(src),
             "prompt": estilo, "lyrics": (TAGS.traduzir_tags(letra) if TAGS else letra), "audio_format": formato_audio,
             "batch_size": max(1, min(4, int(d.get("versoes", 1) or 1)))}
    ref = _resolver_local(d.get("referencia",""))
    if ref: corpo["reference_audio_path"] = ref
    if task_type == "repaint":
        ini = max(0.0, _num(d.get("inicio", 0), 0.0))
        fim = d.get("fim")
        fim = _num(fim, -1) if fim not in (None, "") else -1
        if fim != -1 and fim <= ini:
            return jsonify({"erro": "O fim do trecho precisa ser depois do inicio."}), 400
        corpo.update({"repainting_start": ini, "repainting_end": fim})
    else:  # cover: 1.0 = segue muito o original; 0.2 = so a ideia/estilo
        forca = _int(d.get("fidelidade", 60), 60) / 100.0
        corpo["audio_cover_strength"] = round(max(0.05, min(1.0, forca)), 2)
    try:
        dados = _ace_gerar(corpo, timeout=900)
    except Exception as e:
        log("{} erro: {!r}".format(task_type, e))
        return jsonify({"erro": "O motor falhou: {}".format(e)}), 502
    if d.get("preescuta"):
        return jsonify({"url": dados.get("url"), "urls": dados.get("urls")})
    rot = "Trecho trocado" if task_type == "repaint" else "Recriada"
    for i, u in enumerate(dados.get("urls") or []):
        BIB.add_som("{}: {}".format(rot, (estilo[:24] or os.path.basename(src)))
                    + (" v{}".format(i + 1) if len(dados["urls"]) > 1 else ""),
                    u, tags=["musica", task_type], tipo="musica", source_metadata={"letra": letra})
    ep = GEP.registrar("trocar_trecho" if task_type == "repaint" else "recriar_estilo", estilo or os.path.basename(src),
                       {k: v for k, v in corpo.items() if k in ("repainting_start", "repainting_end", "audio_cover_strength")},
                       _resolver_local(dados.get("url") or ""), conceitos=GEP._palavras_estilo(estilo), log=log)
    capas = _capas_para(dados.get("urls") or [], _titulo_de(letra, estilo), estilo)
    return jsonify({"url": dados.get("url"), "urls": dados.get("urls"), "bruto": dados, "ep": ep, "capas": capas})


@app.route("/api/sugerir_fala", methods=["POST"])
def sugerir_fala():
    """15/11/2026: ideia de TEXTO para a voz ler (anuncio, misterio, calma...),
    escrita pelo gemma3:4b que ja esta no PC (auxiliar, autorizado pelo Douglas)."""
    import orfeu_ideias as IDE
    d = request.json or {}
    tema = _txt(d.get("tema")).strip()
    if not tema:
        return jsonify({"erro": "Escreva o tema da fala."}), 400
    estilo = _txt(d.get("estilo")).strip() or "anuncio"
    seg = max(5, min(180, _int(d.get("segundos", 30), 30)))
    try:
        r = IDE.sugerir(tema, estilo, seg, log=log)
    except Exception as e:
        return jsonify({"erro": "O auxiliar de texto falhou: {}".format(e)}), 502
    r["ep"] = GEP.registrar_alvo("ideia_de_fala", tema, r["arquivo"], "texto sugerido ({})".format(estilo),
                                 {"estilo": estilo, "segundos": seg}, log=log)
    return jsonify(r)


@app.route("/api/anuncio", methods=["POST"])
def gerar_anuncio():
    """16/11/2026 - pilar 3: anuncio que vende. texto (ou tema + melhorar com o
    auxiliar), enfase nos pontos de venda, trilha com ducking (url da biblioteca
    ou nenhuma) e volume de radio."""
    import anuncio as ANU
    d = request.json or {}
    texto = _txt(d.get("texto")).strip()
    tema = _txt(d.get("tema")).strip()
    if not texto and not tema:
        return jsonify({"erro": "Escreva o texto do anuncio (ou o tema para eu escrever)."}), 400
    if not texto:
        try:
            import orfeu_ideias as IDE
            texto = IDE.sugerir(tema, "anuncio", max(10, min(90, _int(d.get("segundos", 30), 30))), log=log)["texto"]
        except Exception as e:
            return jsonify({"erro": "O auxiliar de texto falhou: {}".format(e)}), 502
    melhorado = False
    if texto and d.get("melhorar"):
        try:
            import orfeu_ideias as IDE
            texto, melhorado = IDE.melhorar_para_vender(texto, log=log)
        except Exception as e:
            log("melhorar anuncio: {!r}".format(e))
    voz = _txt(d.get("voz")).strip() or MV.VOZ_XTTS_FEMININA
    pesos = GEP.pesos_anuncio(ANU.PESOS_PADRAO)
    marca = _carimbo()
    voz_wav = os.path.join(OUT_DIR, "_anuncio_voz_{}.wav".format(marca))
    try:
        voz_wav, plano = ANU.falar(texto, voz_wav, voz=voz, velocidade=_int(d.get("veloc", 50), 50), pesos=pesos, log=log)
        trilha = _resolver_local(_txt(d.get("trilha"))) if d.get("trilha") else ""
        nome = "anuncio_{}.mp3".format(marca)
        destino = os.path.join(OUT_DIR, nome)
        ANU.mixar(voz_wav, trilha or None, destino, volume_trilha_db=_num(d.get("volume_trilha_db", -16), -16), log=log)
    except Exception as e:
        log("anuncio erro: {!r}".format(e))
        return jsonify({"erro": "Falha ao gerar o anuncio: {}".format(e)}), 500
    finally:
        try:
            os.remove(voz_wav)
        except Exception:
            pass
    BIB.add_som("Anuncio: " + texto[:28], "/gerados/" + nome, tags=["anuncio", "voz"], tipo="locucao")
    pistas = sorted({p for t in plano if t["enfase"] >= ANU.LIMIAR_FORTE for p in t["pistas"]})
    ep = GEP.registrar("anuncio", texto, {"voz": voz, "trilha": os.path.basename(trilha) if trilha else "nenhuma"},
                       destino, conceitos=[], log=log)
    try:   # liga as pistas de venda usadas ao episodio (o joinha ajusta o peso delas)
        import sqlite3
        if ep:
            with GEP._lock:
                g = GEP._gep()
                try:
                    acao = g.no("anuncio", GEP.ACOES["anuncio"][0], tipo="acao", camada="anuncio")
                    nos = json.loads(g.con.execute("SELECT nos FROM gep_episodios WHERE id=?", (ep,)).fetchone()[0])
                    for p in pistas:
                        n = g.no("pista_venda_" + p, "pista de venda: " + p, tipo="padrao", camada="anuncio")
                        g.aresta(n, acao, "usa", 0.5)
                        nos.append(n)
                    g.con.execute("UPDATE gep_episodios SET nos=? WHERE id=?", (json.dumps(nos), ep))
                    g.con.commit()
                finally:
                    g.fechar()
    except Exception as e:
        log("GEP pistas: {!r}".format(e))
    return jsonify({"url": "/gerados/" + nome, "texto": texto, "plano": plano, "ep": ep, "melhorado": melhorado})


@app.route("/api/gep/feedback", methods=["POST"])
def gep_feedback():
    """Nota do Douglas para um resultado (0 a 1; ou positivo=true/false). Reforca ou
    enfraquece no grafo as ligacoes usadas naquele episodio. Nada e apagado."""
    d = request.json or {}
    ep = _txt(d.get("ep")).strip()
    if not ep:
        return jsonify({"erro": "Falta o id do resultado (ep)."}), 400
    if "nota" in d:
        nota = _num(d.get("nota"), 0.5)
        nota = nota / 10.0 if nota > 1 else nota
    else:
        nota = 1.0 if d.get("positivo") else 0.0
    ok = GEP.feedback(ep, nota, _txt(d.get("texto"))[:600], log=log)
    try:
        import anuncio as ANU
        GEP.ajustar_pesos_anuncio(ep, nota, ANU.PESOS_PADRAO, log=log)   # o joinha ensina onde por enfase
    except Exception as e:
        log("ajuste do anuncio: {!r}".format(e))
    return (jsonify({"ok": True}) if ok else (jsonify({"erro": "Nao consegui gravar."}), 500))


# 01/12/2026: joinha/estrela de uma versao pelo ARQUIVO (as musicas antigas da Biblioteca nao guardam o id do episodio):
# acha o episodio que gerou aquele arquivo; se nao houver, grava um episodio de avaliacao com o arquivo e da a nota nele
@app.route("/api/gep/feedback_arquivo", methods=["POST"])
def gep_feedback_arquivo():
    d = request.json or {}
    cam = _resolver_local(_txt(d.get("url")))
    if not cam:
        return jsonify({"erro": "arquivo nao encontrado"}), 404
    nota = 1.0 if d.get("positivo") else 0.0
    if "nota" in d:
        nota = max(0.0, min(1.0, _num(d.get("nota"), 0.5)))
    ep = None
    try:
        import sqlite3
        con = sqlite3.connect(GEP.ARQ)
        r = con.execute("SELECT id FROM gep_episodios WHERE saida_arquivo=? OR saida_arquivo LIKE ? ORDER BY rowid DESC LIMIT 1",
                        (cam, "%" + os.path.basename(cam))).fetchone()
        con.close()
        ep = r[0] if r else None
    except Exception as e:
        log("feedback por arquivo: {!r}".format(e))
    if not ep:
        ep = GEP.registrar("avaliar_versao", _txt(d.get("titulo"))[:200] or os.path.basename(cam), {}, cam,
                           conceitos=[_txt(d.get("grupo"))[:60]] if d.get("grupo") else (), log=log)
    if not ep:
        return jsonify({"erro": "nao consegui gravar"}), 500
    ok = GEP.feedback(ep, nota, _txt(d.get("texto"))[:600], log=log)
    return jsonify({"ok": bool(ok), "ep": ep})


# 02/12/2026: "ORFEU sugere" estilos de verdade, pelo grafo (sugerir_estilos.py); antes eram 3 fixos
@app.route("/api/sugerir_estilos", methods=["POST"])
def sugerir_estilos_rota():
    import sugerir_estilos as SE
    d = request.get_json(force=True) or {}
    texto = " ".join(_txt(d.get(k)) for k in ("descricao", "letra", "estilo"))
    try:
        return jsonify({"estilos": SE.sugerir(texto, 3)})
    except Exception as e:
        return jsonify({"erro": repr(e)[:200]}), 500


@app.route("/api/sugerir_letra", methods=["POST"])
def sugerir_letra():
    """10/11/2026: o botao 'Sugerir letra' mostrava SEMPRE o mesmo texto fixo.
    Agora o LM do proprio ACE-Step (5Hz-LM 1.7B, local) escreve letra + estilo
    a partir da ideia do usuario (/v1/create_sample)."""
    d = request.json or {}
    ideia = _txt(d.get("ideia")).strip()
    estilo = _txt(d.get("estilo")).strip()
    if not ideia and not estilo:
        return jsonify({"erro": "Descreva a ideia da musica (tema, clima, estilo)."}), 400
    if not _ace_vivo():
        return jsonify({"erro": "O motor de musica nao esta ligado. Clique em 'Ligar motor'."}), 503
    idioma = _txt(d.get("idioma")).strip() or _idioma_letra(ideia) or "pt"
    consulta = ", ".join([x for x in (ideia, estilo) if x])
    try:
        r = _ace_post("/v1/create_sample", {"query": consulta, "vocal_language": idioma,
                                            "instrumental": bool(d.get("instrumental")),
                                            "temperature": max(0.1, min(1.5, _int(d.get("criatividade", 85), 85) / 100.0))},
                      timeout=600)
    except urllib.error.HTTPError as e:
        det = ""
        try:
            det = e.read().decode("utf-8")[:200]
        except Exception:
            pass
        return jsonify({"erro": "O motor recusou (HTTP {}): {}".format(e.code, det)}), 502
    except Exception as e:
        return jsonify({"erro": "Falha ao falar com o motor: {}".format(e)}), 502
    dados = r.get("data") or {}
    if not dados.get("lyrics") and not dados.get("caption"):
        return jsonify({"erro": "O motor nao devolveu letra: {}".format(str(r)[:200])}), 502
    import re as _re
    # o texto do motor perde o "N" de "Não" (vira quebra de linha: "mas\não")
    letra_ok = _re.sub(r"(?<=\S)\n(ão)\b", r" n\1", dados.get("lyrics", "") or "")
    letra_ok = _re.sub(r"\n(ão)\b", r"\nN\1", letra_ok)
    dados["lyrics"] = letra_ok
    return jsonify({"letra": dados.get("lyrics", ""), "estilo": dados.get("caption", ""),
                    "bpm": dados.get("bpm"), "tom": dados.get("key_scale"),
                    "duracao": dados.get("duration"), "idioma": dados.get("vocal_language")})


@app.route("/api/musica_trecho", methods=["POST"])
def musica_trecho():
    """Regera SO o trecho [inicio, fim] (segundos) com o estilo/letra novos."""
    return _ace_edicao(request.json or {}, "repaint")


@app.route("/api/musica_cover", methods=["POST"])
def musica_cover():
    """Recria a musica inteira em outro estilo (fidelidade 5-100)."""
    return _ace_edicao(request.json or {}, "cover")


@app.route("/api/vozes_criadas")
def vozes_criadas():
    return jsonify({"vozes": VZ.listar()})


@app.route("/api/subir", methods=["POST"])
def subir():
    """Sobe um som/instrumento/musica/VIDEO em QUALQUER formato e extrai o audio."""
    if "arquivo" not in request.files:
        return jsonify({"erro": "Envie um arquivo."}), 400
    f = request.files["arquivo"]
    bruto = os.path.join(UP_DIR, "up_{}_{}".format(int(time.time()), os.path.basename(f.filename)))
    f.save(bruto)
    rotulo = os.path.splitext(os.path.basename(f.filename))[0]
    nome = "faixa_{}_{}.mp3".format(_carimbo(), random.randint(1000, 9999))
    destino = os.path.join(OUT_DIR, nome)
    try:
        wav = MV.normalizar(bruto, log=print)
        ff = MV._ffmpeg()
        subprocess.run([ff, "-nostdin", "-y", "-i", wav, "-codec:a", "libmp3lame", "-q:a", "2", destino],
                       capture_output=True, check=True, timeout=300)
        if not os.path.isfile(destino) or os.path.getsize(destino)<100:raise RuntimeError("Conversão não produziu áudio.")
    except Exception as e:
        return jsonify({"erro": "Nao consegui ler esse arquivo: {}".format(e)}), 400
    url = "/gerados/" + nome
    BIB.add_som(rotulo, url, tags=["som", "importado"], tipo="som")
    return jsonify({"nome": rotulo, "url": url})


@app.route("/api/etiquetar", methods=["POST"])
def etiquetar():
    d = request.json or {}
    tags = [t.strip() for t in (d.get("tags") or "").split(",") if t.strip()]
    if not tags:
        return jsonify({"erro": "Escreva ao menos uma etiqueta."}), 400
    som = BIB.etiquetar(d.get("url", ""), tags)
    return jsonify({"ok": True, "som": som})


@app.route("/api/biblioteca")
def biblioteca():
    return jsonify({"sons": BIB.listar(request.args.get("tag")),
                    "favoritos": BIB.favoritos(),
                    "tags": BIB.tags_frequentes()})


@app.route("/api/dna", methods=["POST"])
def dna():
    d = request.json or {}
    url = d.get("url", "")
    src = _resolver_local(url)
    if not src:
        return jsonify({"erro": "Som nao encontrado."}), 400
    try:
        import librosa  # noqa
    except Exception:
        import sys
        subprocess.run([sys.executable, "-m", "pip", "install", "librosa"])
    try:
        import analise as AN
        a = AN.analisar(src)
    except Exception as e:
        return jsonify({"erro": "Falha: {}".format(e)}), 500

    def clamp(x):
        return max(0, min(100, int(round(x))))
    rms = a.get("rms_db") or -30
    pico = a.get("pico_db") or 0
    energia = clamp((rms + 40) / 40.0 * 100)
    dinamica = clamp((pico - rms) / 30.0 * 100)
    ativos = sum(1 for v in a["cromatograma"] if v > 0.5)
    complexidade = clamp(ativos / 12.0 * 100)
    rapido = (a.get("bpm") or 0) >= 110
    if a["escala"] == "Maior":
        emocao = "Alegre/energético" if rapido else "Sereno/luminoso"
    else:
        emocao = "Intenso/dramático" if rapido else "Melancólico/sombrio"
    dna = {"bpm": a["bpm"], "tom": a["tom"], "escala": a["escala"],
           "duracao": a["duracao_fmt"], "energia": energia, "dinamica": dinamica,
           "complexidade": complexidade, "emocao": emocao, "lufs": a.get("lufs"),
           "acordes": a.get("acordes", [])}
    BIB.set_dna(url, dna)
    return jsonify({"dna": dna})


@app.route("/api/motor_instalar", methods=["POST"])
def motor_instalar():
    """Instala um motor sob demanda, direto pela aba Motores IA."""
    mid = (request.json or {}).get("id", "")
    ok, msg = MOT.instalar(mid, log=print)
    MOT.limpar_cache_motores()   # a lista mostra o estado novo na hora
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)


# estado do diagnostico em andamento (compartilhado)
_diag_estado = {"rodando": False, "log": [], "fim": False}


@app.route("/api/motor_diagnosticar", methods=["POST"])
def motor_diagnosticar():
    """Roda o diagnostico profundo (50 formas) de UM motor em background
    e vai acumulando o log. O front consulta /api/motor_diag_status."""
    if _diag_estado["rodando"]:
        return jsonify({"ok": False, "msg": "Ja tem um diagnostico rodando."}), 400
    mid = (request.json or {}).get("id", "")
    try:
        import diagnostico_motores as DIAG
    except Exception as e:
        return jsonify({"ok": False, "msg": "Diagnostico indisponivel: {}".format(e)}), 400
    # descobre o nome do motor no dicionario de diagnostico
    m = MOT.obter(mid)
    nome = m["nome"] if m else mid
    if nome not in DIAG.MOTORES:
        return jsonify({"ok": False, "msg": "Sem diagnostico pra esse motor."}), 400

    _diag_estado.update({"rodando": True, "log": [], "fim": False})

    def _correr():
        orig_log = DIAG.log
        def captura(msg):
            _diag_estado["log"].append(msg)
            orig_log(msg)
        DIAG.log = captura
        try:
            DIAG.testa_motor(nome, DIAG.MOTORES[nome])
        except Exception as e:
            _diag_estado["log"].append("ERRO no diagnostico: {}".format(e))
        finally:
            DIAG.log = orig_log
            _diag_estado["rodando"] = False
            _diag_estado["fim"] = True

    threading.Thread(target=_correr, daemon=True).start()
    return jsonify({"ok": True, "msg": "Diagnostico iniciado."})


@app.route("/api/motor_diag_status")
def motor_diag_status():
    """Devolve o log acumulado do diagnostico em andamento."""
    return jsonify({"rodando": _diag_estado["rodando"],
                    "fim": _diag_estado["fim"],
                    "log": "\n".join(_diag_estado["log"][-200:])})


# estado de trabalhos longos (instalar-tudo / build tools / gerar local), com log ao vivo
_job_estado = {"rodando": False, "log": [], "fim": False, "resultado": None}


def _job_run(fn):
    """Roda uma tarefa longa em background acumulando o log pro front acompanhar."""
    if _job_estado["rodando"]:
        return False
    _job_estado.update({"rodando": True, "log": [], "fim": False, "resultado": None})

    def _log(msg):
        _job_estado["log"].append(str(msg))

    def _correr():
        try:
            fn(_log)
        except Exception as e:
            _job_estado["log"].append("ERRO: {}".format(e))
        finally:
            _job_estado["rodando"] = False
            _job_estado["fim"] = True

    threading.Thread(target=_correr, daemon=True).start()
    return True


@app.route("/api/motores_instalar_tudo", methods=["POST"])
def motores_instalar_tudo():
    """Instala TODOS os motores que ainda faltam (cada um no ambiente certo)."""
    def tarefa(log):
        res = MOT.instalar_faltantes(log=log)
        MOT.limpar_cache_motores()
        oks =[k for k, (ok, _) in res.items() if ok]
        fail = [k for k, (ok, _) in res.items() if not ok]
        log("== FIM == instalados: {} | falharam: {}".format(
            ", ".join(oks) or "-", ", ".join(fail) or "-"))
    if not _job_run(tarefa):
        return jsonify({"ok": False, "msg": "Ja tem uma instalacao rodando."}), 400
    return jsonify({"ok": True, "msg": "Instalando tudo que falta..."})


@app.route("/api/build_tools_status")
def build_tools_status():
    """Diz se o C++ Build Tools do Windows ja esta instalado."""
    return jsonify({"ok": MOT.build_tools_ok()})


@app.route("/api/build_tools_instalar", methods=["POST"])
def build_tools_instalar():
    """Instala o C++ Build Tools (winget, pede permissao de admin/UAC)."""
    def tarefa(log):
        ok, msg = MOT.instalar_build_tools(log=log)
        log(("OK: " if ok else "FALHOU: ") + msg)
    if not _job_run(tarefa):
        return jsonify({"ok": False, "msg": "Ja tem uma instalacao rodando."}), 400
    return jsonify({"ok": True, "msg": "Instalando o C++ Build Tools (aceite a permissao)..."})


@app.route("/api/motor_job_status")
def motor_job_status():
    """Log ao vivo do 'instalar tudo' / 'build tools' / 'gerar local'."""
    return jsonify({"rodando": _job_estado["rodando"],
                    "fim": _job_estado["fim"],
                    "resultado": _job_estado.get("resultado"),
                    "log": "\n".join(_job_estado["log"][-300:])})


@app.route("/api/musica_local", methods=["POST"])
def musica_local():
    """Gera musica com um motor ISOLADO (MusicGen / Stable Audio) rodando na
    venv propria dele — sem depender do servidor ACE-Step. E lento (baixa o
    modelo na 1a vez e gera em CPU), entao roda em background com log ao vivo."""
    import motor_isolado as MI
    d = request.json or {}
    motor = d.get("motor", "musicgen")
    prompt = (d.get("prompt") or d.get("estilo") or "").strip()
    if not prompt:
        return jsonify({"ok": False, "msg": "Descreva a musica (estilo/clima)."}), 400
    if motor not in MI.ISOLADOS:
        return jsonify({"ok": False, "msg": "Motor local desconhecido."}), 400
    if not MI.disponivel(motor):
        return jsonify({"ok": False, "msg": "O {} nao esta instalado. Instale na aba "
                        "Motores IA.".format(MI.ISOLADOS[motor]["nome"])}), 400
    try:
        dur = max(1, min(30, int(float(d.get("duracao", 8) or 8))))
    except Exception:
        dur = 8
    nome = "musica_{}.wav".format(_carimbo())
    saida = os.path.join(OUT_DIR, nome)

    def tarefa(log):
        ok, res = MI.rodar(motor, {"prompt": prompt, "duracao": dur, "saida": saida},
                           timeout=3600, log=log)
        if ok and os.path.exists(res):
            url = "/gerados/" + os.path.basename(res)
            try:
                BIB.add_som("Musica: " + prompt[:28], url,
                            tags=["musica", "gerada", motor], tipo="musica")
            except Exception:
                pass
            _job_estado["resultado"] = url
            log("PRONTO: " + url)
        else:
            log("FALHOU: " + str(res))

    if not _job_run(tarefa):
        return jsonify({"ok": False, "msg": "Ja tem um trabalho rodando."}), 400
    return jsonify({"ok": True, "msg": "Gerando no {}...".format(MI.ISOLADOS[motor]["nome"])})


@app.route("/api/voz_presets")
def voz_presets():
    import voz_morph as VM
    return jsonify({"presets": VM.PRESETS_VOZ})


@app.route("/api/morph", methods=["POST"])
def morph():
    """Transforma uma voz: TOM (pitch) + TIMBRE (formante) + BRILHO."""
    import voz_morph as VM
    d = request.json or {}
    url = d.get("url", "")
    src = _resolver_local(url)
    if not src:
        return jsonify({"erro": "Som nao encontrado."}), 400
    nome = "voz_morph_{}.mp3".format(_carimbo())
    destino = os.path.join(OUT_DIR, nome)
    try:
        VM.morph(src, destino, tom=float(d.get("tom", 0)),
                 timbre=float(d.get("timbre", 0)), brilho=float(d.get("brilho", 0)),
                 log=print)
    except Exception as e:
        return jsonify({"erro": "Falha ao transformar: {}".format(e)}), 500
    if d.get("salvar"):
        BIB.add_som(d.get("nome") or "Voz transformada", "/gerados/" + nome,
                    tags=["voz-transformada"], tipo="voz")
    return jsonify({"url": "/gerados/" + nome})


@app.route("/api/medir", methods=["POST"])
def medir():
    """Mede LUFS, pico e RMS de um audio (medidores do master)."""
    d = request.json or {}
    url = d.get("url", "")
    src = _resolver_local(url)
    if not src:
        return jsonify({"erro": "Audio nao encontrado."}), 400
    try:
        import analise as AN
        lufs, pico, rms = AN._niveis(src)
        return jsonify({"lufs": lufs, "pico_db": pico, "rms_db": rms})
    except Exception as e:
        return jsonify({"erro": "Falha ao medir: {}".format(e)}), 500


@app.route("/api/motores")
def motores():
    return jsonify({"motores": MOT.listar()})


@app.route("/api/analisar", methods=["POST"])
def analisar():
    f = request.files.get("arquivo")
    if not f:
        return jsonify({"erro": "Envie um arquivo de audio."}), 400
    bruto = os.path.join(UP_DIR, "an_{}_{}".format(int(time.time()), os.path.basename(f.filename)))
    f.save(bruto)
    try:
        import librosa  # noqa
    except Exception:
        import sys
        subprocess.run([sys.executable, "-m", "pip", "install", "librosa"])
    try:
        import analise as AN
        return jsonify(AN.analisar(bruto))
    except Exception as e:
        return jsonify({"erro": "Falha na analise: {}".format(e)}), 500


@app.route("/api/aprendizado")
def aprendizado_resumo():
    favs = BIB.favoritos()
    presets = AP.carregar_presets()
    return jsonify({
        "favoritos": len(favs),
        "presets": len(presets),
        "vozes_criadas": len(VZ.listar()),
        "sons": len(BIB.listar()),
        "top_tags": BIB.tags_frequentes()[:8],
    })


@app.route("/api/hardware")
def hardware():
    gpu = MV.info_dispositivo()
    ram = None
    try:
        import psutil
        vm = psutil.virtual_memory()
        ram = {"usada": round(vm.used / 1e9, 1), "total": round(vm.total / 1e9, 1)}
    except Exception:
        pass
    return jsonify({"gpu": gpu, "ram": ram})


@app.route("/api/config", methods=["GET", "POST"])
def config():
    if request.method == "POST":
        return jsonify(CFG.salvar(request.json or {}))
    return jsonify(CFG.obter())


def _resolver_itens(urls):
    """Junta os urls do projeto com os dados da biblioteca (nome/tipo/dna)."""
    porurl = {s["url"]: s for s in BIB.listar()}
    itens, stats = [], {}
    for u in urls:
        s = porurl.get(u, {"url": u, "nome": os.path.basename(u), "tipo": "som", "tags": []})
        itens.append(s)
        stats[s.get("tipo", "som")] = stats.get(s.get("tipo", "som"), 0) + 1
    return itens, stats


def _project_api(fn):
    @functools.wraps(fn)
    def wrapped(*args,**kwargs):
        try:return fn(*args,**kwargs)
        except (ValueError,TypeError) as exc:return jsonify(erro=str(exc)),422
        except (sqlite3.Error,OSError) as exc:return jsonify(erro="Central de Projetos indisponível; dados preservados: "+str(exc)),503
    return wrapped

@app.route("/api/projetos")
@_project_api
def projetos():
    return jsonify({"projetos": PRJ.listar()})

@app.get("/api/projetos/estado")
@_project_api
def projetos_estado():
    return jsonify(PRJ.estado())

@app.get("/api/projetos/exportar")
@_project_api
def projetos_exportar():
    return Response(json.dumps(PRJ.exportar(),ensure_ascii=False,indent=2),
                    mimetype="application/json",
                    headers={"Content-Disposition":"attachment; filename=projetos-exportacao.json"})



@app.route("/api/musica_status")
def musica_status():
    return jsonify({"online": _ace_vivo(),
                    "baixado": os.path.exists(os.path.join(ACE_DIR, "pyproject.toml")),
                    "url": ACE_STEP_URL})


def _desligar_motor_musica(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        proc.terminate()


@app.route("/api/ligar_musica", methods=["POST"])
def ligar_musica():
    """Liga o servidor de API do ACE-Step (uv run acestep-api). Baixa modelos na 1a vez."""
    if _ace_vivo():
        return jsonify({"ok": True, "msg": "Motor de musica ja esta ligado."})
    if not os.path.exists(os.path.join(ACE_DIR, "pyproject.toml")):
        return jsonify({"erro": "ACE-Step nao esta baixado. Rode o INSTALAR.bat."}), 400
    # usa direto o acestep-api.exe da .venv do motor (o "uv run" tentava
    # re-sincronizar o ambiente a cada vez) e aponta os pesos para o E:
    # (o acestep-api.exe e um "trampolim" do uv que quebrou quando a pasta foi
    # movida de Downloads para o D:; o python.exe da .venv continua valido)
    try:cmd=ace_command(ACE_DIR)
    except RuntimeError as exc:return jsonify({"erro":str(exc)}),503
    env = dict(os.environ)
    env.setdefault("ACESTEP_API_PORT", ACE_STEP_URL.rsplit(":", 1)[-1].split("/")[0])
    if os.path.isdir(ACE_CHECKPOINTS):
        env.setdefault("ACESTEP_CHECKPOINTS_DIR", ACE_CHECKPOINTS)
        # pesos ja estao no disco: nao deixar o motor baixar GBs escondido.
        # (a API do motor procura em <ACE_DIR>\checkpoints, que e uma juncao
        #  para E:\MODELOS_AI\ACE-Step-1.5 criada em 10/11/2026)
        env.setdefault("HF_HUB_OFFLINE", "1")
        # o LM que escreve letra/legenda: o padrao do motor e o 0.6B (nao
        # baixado); o 1.7B ja esta no E:. vllm nao roda no Windows -> pt.
        if os.path.isdir(os.path.join(ACE_CHECKPOINTS, "acestep-5Hz-lm-1.7B")):
            env.setdefault("ACESTEP_LM_MODEL_PATH", "acestep-5Hz-lm-1.7B")
        env.setdefault("ACESTEP_LM_BACKEND", "pt")
    try:
        # sem janela preta: o que o motor escreve vai para um arquivo, e ele desliga junto com o ORFEU
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with open(os.path.join(OUT_DIR, "_motor_musica.log"), "ab") as saida:
            proc = subprocess.Popen(cmd, cwd=ACE_DIR, creationflags=flags, env=env, stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.STDOUT)
        import atexit
        atexit.register(_desligar_motor_musica, proc)
        return jsonify({"ok": True, "msg": "Ligando o motor de musica. Pode levar alguns minutos."})
    except Exception as e:
        return jsonify({"erro": "Nao consegui ligar: {}".format(e)}), 500


@app.route("/api/diagnostico")
def diagnostico():
    itens = REP.diagnostico()
    problemas = sum(1 for i in itens if not i["ok"])
    return jsonify({"itens": itens, "problemas": problemas})


@app.route("/api/reparar", methods=["POST"])
def reparar():
    return jsonify({"acoes": REP.reparar()})


@app.route("/api/projeto")
@_project_api
def projeto():
    p = PRJ.obter(int(request.args.get("id", 0)))
    if not p:
        return jsonify({"erro": "nao encontrado"}), 404
    itens, stats = _resolver_itens(p["itens"])
    return jsonify({"id": p["id"], "nome": p["nome"], "criado": p["criado"],
                    "itens": itens, "stats": stats, "total": len(itens)})


@app.route("/api/projeto_criar", methods=["POST"])
@_project_api
def projeto_criar():
    return jsonify(PRJ.criar((request.json or {}).get("nome", "Projeto")))


@app.route("/api/projeto_add", methods=["POST"])
@_project_api
def projeto_add():
    d = request.json or {}
    ok = PRJ.add_item(int(d.get("id", 0)), d.get("url", ""))
    return jsonify({"ok": ok is not None})


@app.route("/api/projeto_remove", methods=["POST"])
@_project_api
def projeto_remove():
    d = request.json or {}
    p=PRJ.remove_item(int(d.get("id", 0)), d.get("url", ""))
    return jsonify({"ok": p is not None})


@app.route("/api/projeto_apagar", methods=["POST"])
@_project_api
def projeto_apagar():
    return jsonify({"ok": PRJ.apagar(int((request.json or {}).get("id", 0)))})

@app.post("/api/projeto_renomear")
@_project_api
def projeto_renomear():
    d=request.json or {}
    p=PRJ.renomear(int(d.get("id",0)),d.get("nome"))
    if p is None:return jsonify(erro="Projeto não encontrado"),404
    return jsonify(p)


@app.route("/api/sistema")
def sistema():
    import sys
    try:
        ver = subprocess.run([MV._ffmpeg(), "-version"], capture_output=True, text=True)
        ffv = (ver.stdout or "").splitlines()[0][:40] if ver.stdout else "?"
    except Exception:
        ffv = "?"
    ram = None
    try:
        import psutil
        vm = psutil.virtual_memory()
        ram = {"usada": round(vm.used / 1e9, 1), "total": round(vm.total / 1e9, 1)}
    except Exception:
        pass
    return jsonify({
        "gpu": MV.info_dispositivo(), "ram": ram,
        "python": sys.version.split()[0], "ffmpeg": ffv, "versao": "1.0.0",
        "sons": len(BIB.listar()), "presets": len(AP.carregar_presets()),
        "vozes": len(VZ.listar()),
    })


@app.route("/api/limpar_cache", methods=["POST"])
def limpar_cache():
    if not CACHE:return jsonify({"erro":"Cache indisponível."}),503
    n=CACHE.limpar_contagem()
    return jsonify({"apagados":n,"arquivos_apagados":0,"mensagem":"Índice limpo. Áudios e projetos preservados."})


@app.route("/api/backup", methods=["POST"])
def backup():
    import backup_local
    try:return jsonify(backup_local.criar(DATA_ROOT))
    except (OSError,ValueError,RuntimeError) as e:return jsonify({"erro":str(e)}),422


@app.get("/api/backup/listar")
def backup_listar():
    import recuperacao_local
    return jsonify(backups=recuperacao_local.listar(DATA_ROOT))

@app.post("/api/backup/recuperar")
def backup_recuperar():
    import recuperacao_local
    try:
        if "arquivo" in request.files:
            return jsonify(recuperacao_local.importar_zip(DATA_ROOT,request.files["arquivo"].stream,request.form.get("historico")=="1"))
        d=request.get_json(silent=True)
        if not isinstance(d,dict):raise ValueError("Selecione um backup.")
        return jsonify(recuperacao_local.recuperar_local(DATA_ROOT,d.get("nome"),d.get("historico") is True))
    except (OSError,ValueError,RuntimeError,TypeError) as e:return jsonify(erro=str(e)),422

@app.route("/api/logs")
def logs():
    p = os.path.join(DATA_ROOT, "orfeu_log.txt")
    try:
        with open(p, "r", encoding="utf-8") as f:
            linhas = f.readlines()[-40:]
        return jsonify({"logs": "".join(linhas)})
    except Exception:
        return jsonify({"logs": "(sem logs ainda)"})


@app.route("/api/atualizacao_verificar")
def atualizacao_verificar():
    """Verifica se ha atualizacao do ORFEU (sem aplicar)."""
    try:
        import atualizador
        return jsonify(atualizador.verificar())
    except Exception as e:
        return jsonify({"disponivel": False, "motivo": str(e)})


@app.route("/api/atualizacao_aplicar", methods=["POST"])
def atualizacao_aplicar():
    """Aplica a atualizacao (git pull) com anti-loop e, se algo mudou,
    reinicia o ORFEU automaticamente. Anti-loop garante que nunca entra
    em ciclo de reinicio."""
    try:
        import atualizador
        r = atualizador.aplicar()
        if r.get("mudou"):
            # agenda o reinicio pra depois da resposta chegar no front
            def _reiniciar():
                import time as _t
                _t.sleep(1.5)
                atualizador.reiniciar()
                os._exit(0)  # fecha a instancia atual
            threading.Thread(target=_reiniciar, daemon=True).start()
        return jsonify(r)
    except Exception as e:
        return jsonify({"ok": False, "mudou": False, "msg": str(e)})


@app.route("/api/apagar", methods=["POST"])
def apagar():
    d = request.json or {}
    ok = BIB.apagar(d.get("url", ""))
    return jsonify({"ok":ok,"arquivo_preservado":True})


@app.get("/api/biblioteca/lixeira")
def biblioteca_lixeira():return jsonify({"sons":BIB.lixeira()})


@app.post("/api/biblioteca/restaurar")
def biblioteca_restaurar():
    d=request.get_json(silent=True) or {}
    if not isinstance(d,dict):return jsonify({"erro":"Pedido inválido."}),400
    return jsonify({"ok":BIB.restaurar(d.get("url",""))})


@app.route("/api/favoritar", methods=["POST"])
def favoritar():
    d = request.json or {}
    som = BIB.favoritar(d.get("url", ""), d.get("fav", True))
    return jsonify({"ok": som is not None})


STEMPRO.registrar(app, OUT_DIR, MV._ffmpeg)


@app.route("/api/extrair_url", methods=["POST"])
def extrair_url():
    """Extrai as faixas (stems) de um som que JA esta na biblioteca."""
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    if not os.path.exists(src):
        return jsonify({"erro": "Som nao encontrado."}), 400
    try:
        import demucs.separate  # noqa
    except Exception:
        return jsonify({"erro": "Demucs nao instalado. Rode o INSTALAR."}), 503
    saida = tempfile.mkdtemp(prefix="stems_", dir=OUT_DIR)
    os.makedirs(saida, exist_ok=True)
    disp = ["-d", "cuda"] if MV.tem_cuda() else ["-d", "cpu"]
    modelo = "htdemucs" if d.get("camadas") == 4 else "htdemucs_6s"
    formato_stem = d.get("formato", "mp3")
    if formato_stem not in ("mp3", "wav32"):
        return jsonify({"erro": "Formato de separação inválido."}), 400
    codec_stem = ["--float32"] if formato_stem == "wav32" else ["--mp3"]
    ext_stem = ".wav" if formato_stem == "wav32" else ".mp3"
    try:
        import sys
        subprocess.run([sys.executable, "-m", "demucs", "-n", modelo, "-o", saida]
                       + codec_stem + disp + [src], check=True)
        faixas = []
        for raiz, _, arqs in os.walk(saida):
            for a in arqs:
                if a.lower().endswith(ext_stem):
                    rel = os.path.relpath(os.path.join(raiz, a), OUT_DIR)
                    url = "/gerados/" + rel.replace("\\", "/")
                    tipo = os.path.splitext(a)[0]
                    faixas.append({"nome": tipo, "url": url})
                    BIB.add_som("Camada " + tipo, url, tags=[tipo, "camada"], tipo="camada")
        if not faixas:
            return jsonify({"erro": "Separação não produziu pistas no formato solicitado."}), 502
        return jsonify({"faixas": faixas, "formato": formato_stem})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/api/separar_vozes", methods=["POST"])
def separar_vozes():
    """Separa VOZES DIFERENTES de uma mesma faixa (ex.: 2 personagens
    dublando caem juntos no 'vocals' do Demucs). Faz diarizacao leve:
    detecta os trechos com voz, extrai caracteristicas timbricas (MFCC)
    de cada trecho, agrupa por similaridade e gera 1 faixa de audio por
    voz identificada. Nao precisa de modelo pesado nem token."""
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    n_vozes = _int(d.get("vozes", 0), 0)  # 0 = detectar automaticamente
    if not src or not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400
    try:
        import numpy as np
        import librosa
        from sklearn.cluster import AgglomerativeClustering
        y, sr = librosa.load(src, sr=16000, mono=True)
        # 10/11/2026: separador v2 (diarizacao.py). A v1 (MFCC medio + limiar
        # fixo 55) acertava o numero de vozes em 3,3% dos dialogos de teste.
        import diarizacao as DZ
        segs, labels, n_grupos, _det = DZ.separar(y, sr, n_vozes=n_vozes)
        if n_grupos < 2:
            return jsonify({"faixas": [], "n_vozes": n_grupos,
                            "aviso": "Achei uma voz so (ou nenhuma) neste audio."})
        # 4) monta uma faixa de audio por voz (silencia o resto)
        faixas = []
        base = os.path.splitext(os.path.basename(src))[0]
        import soundfile as sf
        for g in sorted(set(labels)):
            saida_y = np.zeros_like(y)
            for (ini, fim), lab in zip(segs, labels):
                if lab == g:
                    saida_y[ini:fim] = y[ini:fim]
            nome_arq = "{}_voz{}.wav".format(base, g + 1)
            caminho = os.path.join(OUT_DIR, nome_arq)
            sf.write(caminho, saida_y, sr)
            url = "/gerados/" + nome_arq
            faixas.append({"nome": "Voz " + str(g + 1), "url": url})
            BIB.add_som("Voz " + str(g + 1) + " (" + base + ")", url,
                        tags=["voz", "diarizacao"], tipo="camada")
        return jsonify({"faixas": faixas, "n_vozes": n_grupos})
    except Exception as e:
        return jsonify({"erro": "Nao consegui separar as vozes: {}".format(e)}), 500
def _titulo_de(letra, estilo):
    """Titulo curto: 1a linha cantada da letra (sem [tags]) ou o estilo."""
    for l in (letra or "").splitlines():
        l = l.strip()
        if l and not l.startswith("["):
            return l[:40].rstrip(",.;:!?")
    return (estilo or "Sem titulo").split(",")[0][:40].strip().title()


def _capas_para(urls, titulo, estilo):
    """16/11/2026 (V9): capa de cada versao, feita pelo proprio Orfeu a partir do
    DNA da musica (capa.py; sem modelo de imagem). Devolve lista de urls (ou None)."""
    out = []
    try:
        import capa as CAPA
        import dna_sonoro as DNA
    except Exception:
        return [None] * len(urls)
    for i, u in enumerate(urls):
        try:
            cam = _resolver_local(u)
            d = DNA.dna(cam, log=lambda *a: None)
            nome = "capa_" + os.path.splitext(os.path.basename(cam))[0] + ".jpg"
            CAPA.gerar(d if not d.get("erro") else {}, os.path.join(OUT_DIR, nome), titulo, estilo, semente=os.path.basename(cam))
            out.append("/gerados/" + nome)
        except Exception as e:
            log("capa falhou: {!r}".format(e))
            out.append(None)
    return out


def _carimbo():
    """Marca unica para nome de arquivo (10/11/2026: dois pedidos no mesmo
    segundo SOBRESCREVIAM o arquivo um do outro)."""
    return "{}{:03d}".format(int(time.time() * 1000), random.randint(0, 999))


def _txt(v):
    """Texto seguro (bateria de estresse 10/11/2026: numero/lista no lugar de
    texto derrubava rotas com erro 500)."""
    if isinstance(v, str):
        return v
    if v is None or isinstance(v, (bool, list, dict)):
        return ""
    return str(v)


def _num(v, padrao=0.0):
    try:
        x = float(v)
        return padrao if (x != x or x in (float("inf"), float("-inf"))) else x
    except Exception:
        return padrao


def _int(v, padrao=0):
    try:
        x = float(v)
        if x != x or x in (float("inf"), float("-inf")):
            return padrao
        return int(x)
    except Exception:
        return padrao


def _resolver_local(url):
    """Acha o ARQUIVO de um som da biblioteca. 10/11/2026 (achado na bateria de
    estresse): url vazia virava a PASTA gerados/ (que existe), e o Demucs
    rodava em cima da pasta inteira. Agora so devolve arquivo de verdade, e
    nunca sai da pasta do app."""
    url = url if isinstance(url, str) else ""
    if not url.strip():
        return ""
    rel = url.replace("\\", "/").lstrip("/")
    if rel.startswith("gerados/"):
        rel = rel[len("gerados/"):]
    if url.replace('\\','/').lstrip('/').startswith('gerados/'):
        try:
            mining=generated_mining(DATA_ROOT,rel)
            return str(mining) if mining.is_file() else ''
        except ValueError:return ''
    for cand in (os.path.join(OUT_DIR, rel), os.path.join(OUT_DIR, os.path.basename(rel)),
                 os.path.join(DATA_ROOT, url.lstrip("/"))):
        cand = os.path.realpath(cand)
        try:inside=os.path.commonpath([os.path.realpath(DATA_ROOT),cand])==os.path.realpath(DATA_ROOT)
        except ValueError:inside=False
        if inside and os.path.isfile(cand):
            return cand
    return ""


@app.route("/api/editar", methods=["POST"])
def editar():
    """Prévia: aplica os efeitos manuais num som e devolve pra ouvir."""
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    if not os.path.exists(src):
        return jsonify({"erro": "Som nao encontrado. Escolha um da biblioteca."}), 400
    nome = "previa_edit_{}.mp3".format(_carimbo())
    destino = os.path.join(OUT_DIR, nome)
    MV.processar(src, destino, d.get("params", {}), log=print)
    prm = d.get("params", {}) if isinstance(d.get("params"), dict) else {}
    ep = GEP.registrar("efeitos", os.path.basename(src), {k: _num(v, 0) for k, v in prm.items()}, destino, log=log)
    return jsonify({"url": "/gerados/" + nome, "ep": ep})


@app.route("/api/editar_musica", methods=["POST"])
def editar_musica():
    """17/11 (V9): o menu Edit/Remix do Suno no Orfeu, local e sem credito: cortar, remover trecho, inverter,
    velocidade, fade in/out, FINAL SUAVE (conserta final cortado seco), amostra em loop e mashup."""
    import edicao_musica as EM
    d = request.json or {}
    src = _resolver_local(_txt(d.get("url")))
    if not src or not os.path.exists(src):
        return jsonify({"erro": "Musica nao encontrada."}), 400
    op = _txt(d.get("op"))
    p = d.get("params") if isinstance(d.get("params"), dict) else {}
    if op == "mashup":
        p["outro_cam"] = _resolver_local(_txt(p.get("outro")))
    nome = "edit_{}_{}.mp3".format(op, _carimbo())
    destino = os.path.join(OUT_DIR, nome)
    try:
        EM.aplicar(op, src, destino, p)
    except Exception as e:
        return jsonify({"erro": "Nao deu: {}".format(e)}), 400
    url = "/gerados/" + nome
    titulo = _txt(d.get("titulo")) or os.path.basename(src)
    BIB.add_som("{} ({})".format(titulo[:40], op.replace("_", " ")), url, tags=["musica", "editada", op], tipo="musica")
    ep = GEP.registrar("editar_musica", "{} {}".format(op, os.path.basename(src))[:600],
                       {k: _num(v, 0) for k, v in p.items() if k not in ("outro", "outro_cam", "manter_tom")}, destino, log=log)
    return jsonify({"url": url, "ep": ep, "op": op})


@app.route("/api/final_seco", methods=["POST"])
def api_final_seco():
    import edicao_musica as EM
    src = _resolver_local(_txt((request.json or {}).get("url")))
    if not src or not os.path.exists(src):
        return jsonify({"erro": "Musica nao encontrada."}), 400
    seco, forca = EM.final_seco(src)
    return jsonify({"seco": seco, "forca_final": forca})


@app.route("/api/mixar", methods=["POST"])
def mixar():
    """25/11 (V9): ESTUDIO - mistura as faixas separadas com volume (dB), pan (-1..1), mudo e solo, e grava o mix."""
    d = request.json or {}
    faixas = [f for f in (d.get("faixas") or []) if isinstance(f, dict)]
    algum_solo = any(f.get("solo") for f in faixas)
    ativas = []
    for f in faixas:
        if f.get("mudo") or (algum_solo and not f.get("solo")):
            continue
        cam = _resolver_local(_txt(f.get("url")))
        if not cam or not os.path.isfile(cam):
            return jsonify({"erro": "Uma faixa ativa não está disponível; mixagem cancelada."}), 400
        ativas.append((cam, max(-60.0, min(12.0, _num(f.get("ganho_db", 0), 0.0))), max(-1.0, min(1.0, _num(f.get("pan", 0), 0.0)))))
    if not ativas:
        return jsonify({"erro": "Nenhuma faixa ativa para misturar."}), 400
    try:
        fmt = MIXPRO.formato(d.get("formato", "mp3"))
        taxa = d.get("taxa_hz", 48000)
        if taxa not in (44100, 48000):
            raise ValueError("Taxa de amostragem inválida.")
        nome = "mix_{}{}".format(_carimbo(), MIXPRO.FORMATOS[fmt][0])
        destino = os.path.join(OUT_DIR, nome)
        MIXPRO.mixar(MV._ffmpeg(), ativas, destino, fmt, taxa)
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        return jsonify({"erro": str(e)}), 422
    url = "/gerados/" + nome
    titulo = _txt(d.get("titulo")) or "Mix do Estudio"
    BIB.add_som(titulo[:50], url, tags=["musica", "mix", "estudio"], tipo="musica")
    ep = GEP.registrar("mixar", titulo[:600], {"faixas": float(len(ativas)), "solo": bool(algum_solo),
                                               "ganho_medio_db": sum(a[1] for a in ativas) / len(ativas)}, destino, log=log)
    return jsonify({"url": url, "ep": ep, "faixas_usadas": len(ativas), "formato": fmt, "taxa_hz": taxa})


# ------------------------------------------------------------------ 25/11 ESTUDIO DE VOZES (catalogo, ouvir, falar, misturar)
def _ficha_voz(refs):
    pasta = os.path.dirname(refs[0]) if refs else ""
    f = os.path.join(pasta, "ficha.json")
    if os.path.exists(f):
        try:
            return json.load(open(f, encoding="utf-8"))
        except Exception:
            pass
    return {}


@app.route("/api/vozes_catalogo")
def vozes_catalogo():
    out = []
    for nome, refs in AP.carregar_clones().items():
        refs = [r for r in refs if os.path.exists(r)]
        if not refs:
            continue
        fi = _ficha_voz(refs)
        out.append({"nome": nome, "amostras": len(refs), "genero": fi.get("genero", ""), "nota_doug": fi.get("nota_doug_rodada2"),
                    "origem": fi.get("origem", "clone feito no Orfeu"), "ouvir": "/api/voz_amostra?nome=" + urllib.parse.quote(nome)})
    out.sort(key=lambda v: (-(v["nota_doug"] or 0), v["nome"]))
    return jsonify({"vozes": out})


@app.route("/api/voz_amostra")
def voz_amostra():
    nome = _txt(request.args.get("nome"))
    refs = [r for r in AP.carregar_clones().get(nome, []) if os.path.exists(r)]
    if not refs:
        return jsonify({"erro": "voz nao encontrada"}), 404
    i = max(0, min(len(refs) - 1, _int(request.args.get("i", 0), 0)))
    return send_from_directory(os.path.dirname(refs[i]), os.path.basename(refs[i]))


@app.route("/api/falar_vozes", methods=["POST"])
def falar_vozes():
    """Fala o texto com 1 voz do catalogo, ou com a MISTURA de 2 ou 3 vozes (o XTTS junta as amostras de todas).
    'salvar_como' guarda a mistura como voz nova no catalogo."""
    d = request.json or {}
    texto = _txt(d.get("texto")).strip()
    vozes = [v for v in (d.get("vozes") or []) if isinstance(v, str)][:3]
    if not texto or not vozes:
        return jsonify({"erro": "Escolha a voz (ou 2 para misturar) e escreva o texto."}), 400
    import voz_tom as VT
    cl = AP.carregar_clones()
    refs_por_voz = [[r for r in cl.get(v, []) if os.path.exists(r)][:4] for v in vozes]
    refs_por_voz = [r for r in refs_por_voz if r]
    if not refs_por_voz:
        return jsonify({"erro": "As vozes escolhidas nao tem amostras."}), 400
    if len(refs_por_voz) > 1:      # mistura de verdade: pedacos INTERCALADOS de cada voz num arquivo so
        ref_uso = VT.referencia_misturada(refs_por_voz, os.path.join(UP_DIR, "mistura_{}.wav".format(_carimbo())))
        refs = [ref_uso]
    else:
        refs = refs_por_voz[0]
        ref_uso = refs if len(refs) > 1 else refs[0]
    alvo_hz = VT.alvo_das_vozes(refs_por_voz)
    nome_lbl = " + ".join(vozes)
    nome = "voz_{}_{}.mp3".format("mistura" if len(vozes) > 1 else "catalogo", _carimbo())
    destino = os.path.join(OUT_DIR, nome)
    try:
        MV.gerar_clonado(texto, destino, ref_uso, idioma=_txt(d.get("idioma")) or "pt", log=print)
    except Exception as e:
        return jsonify({"erro": "Falha ao falar: {}".format(e)}), 500
    # o clone cai 2-3 semitons: volta para o tom das vozes escolhidas
    tom_st = 0.0
    if d.get("corrigir_tom", True):
        try:
            tom_st = VT.corrigir_tom(destino, alvo_hz, VT.deslocar)
        except Exception as e:
            log("corrigir tom: " + repr(e))
    BIB.add_som("Voz: " + nome_lbl[:60], "/gerados/" + nome, tags=["voz", "estudio-de-vozes"] + (["mistura"] if len(vozes) > 1 else []), tipo="voz")
    salvar = _txt(d.get("salvar_como")).strip()
    if salvar and len(vozes) > 1:
        AP.adicionar_clone(salvar, refs)
    ep = GEP.registrar("clonar_voz", texto[:600], {"voz": nome_lbl[:110], "vozes_misturadas": float(len(vozes)), "referencias": float(len(refs)),
                                                    "tom_alvo_hz": round(alvo_hz, 1), "tom_corrigido_st": tom_st},
                       destino, log=log)
    return jsonify({"url": "/gerados/" + nome, "ep": ep, "salva": bool(salvar and len(vozes) > 1), "tom_alvo_hz": round(alvo_hz, 1),
                    "tom_corrigido_st": tom_st})


# 30/11/2026 (pedido do doug): bancada de musica em codigo (estilo Strudel) - guarda o codigo e aprende no grafo
CODIGO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bancada_codigo")


@app.route("/api/codigo_musica", methods=["GET", "POST"])
def codigo_musica():
    import re as _re
    import time as _t
    os.makedirs(CODIGO_DIR, exist_ok=True)
    if request.method == "GET":
        itens = []
        for f in sorted(os.listdir(CODIGO_DIR), reverse=True):
            if f.endswith(".json"):
                try:
                    itens.append(json.load(open(os.path.join(CODIGO_DIR, f), encoding="utf-8")))
                except Exception:
                    pass
        return jsonify({"itens": itens})
    d = request.get_json(force=True) or {}
    codigo = str(d.get("codigo") or "")[:20000]
    titulo = str(d.get("titulo") or "sem nome")[:120]
    if not codigo.strip():
        return jsonify({"erro": "codigo vazio"}), 400
    nome = _t.strftime("%Y%m%d_%H%M%S") + "_" + (_re.sub(r"[^A-Za-z0-9]+", "_", titulo).strip("_")[:40] or "musica")
    funcoes = sorted(set(_re.findall(r"\.?([a-zA-Z]+)\(", codigo)))
    sons = sorted(set(w for txt in _re.findall(r"s\(\s*\"([^\"]*)\"", codigo) for w in _re.findall(r"[a-z]+", txt)))
    item = {"titulo": titulo, "codigo": codigo, "data": _t.strftime("%d/%m/%Y %H:%M"), "tipo": d.get("tipo", "codigo"),
            "bpm": d.get("bpm"), "funcoes": funcoes, "sons": sons, "arquivo": nome + ".json"}
    caminho = os.path.join(CODIGO_DIR, nome + ".json")
    json.dump(item, open(caminho, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        import orfeu_gep as _G
        _G.registrar("codigo_musical", titulo, {"bpm": float(d.get("bpm") or 0), "camadas": float(codigo.count("s(") + codigo.count("note(") + codigo.count("n(")),
                                                 "funcoes": float(len(funcoes))}, caminho,
                     conceitos=["funcao " + f for f in funcoes[:20]] + ["som " + x for x in sons[:20]])
    except Exception as e:
        item["grafo_erro"] = repr(e)[:160]
    return jsonify(item)


# 01/12/2026: exportar MIDI de uma faixa (melodia pelo pYIN ou bateria por batida) - feito por conta, sem modelo de fora
@app.route("/api/midi_faixa", methods=["POST"])
def midi_faixa():
    import midi_orfeu as _M
    d = request.get_json(force=True) or {}
    cam = _resolver_local(d.get("url") or "")
    if not cam:
        return jsonify({"erro": "faixa nao encontrada"}), 404
    nome = str(d.get("nome") or "faixa")
    tipo = "bateria" if nome in ("drums", "bateria") else ("baixo" if nome in ("bass", "baixo") else "melodia")
    pasta = os.path.join(OUT_DIR, "midi")
    os.makedirs(pasta, exist_ok=True)
    base = os.path.splitext(os.path.basename(cam))[0][:60] + "_" + nome + ".mid"
    destino = os.path.join(pasta, base)
    try:
        r = _M.exportar(cam, destino, tipo, nome)
    except Exception as e:
        return jsonify({"erro": repr(e)[:200]}), 500
    try:
        import orfeu_gep as _G
        _G.registrar("exportar_midi", f"MIDI da faixa {nome}", {"notas": float(r["notas"]), "bpm": float(r["bpm"])}, destino,
                     conceitos=["midi " + tipo])
    except Exception:
        pass
    r.update({"url": "/gerados/midi/" + base, "arquivo": destino, "tipo": tipo})
    return jsonify(r)


@app.route("/api/salvar_voz", methods=["POST"])
def salvar_voz():
    """Salva a edicao como uma VOZ NOVA (cadeia de efeitos nomeada) + amostra."""
    d = request.json or {}
    nome = (d.get("nome") or "").strip()
    if not nome:
        return jsonify({"erro": "De um nome para a voz."}), 400
    params = d.get("params", {})
    VZ.salvar(nome, params)
    # renderiza uma amostra e guarda na biblioteca, etiquetada
    src = _resolver_local(d.get("url", ""))
    if os.path.exists(src):
        amostra = "voz_{}_{}.mp3".format(nome.replace(" ", "_"), _carimbo())
        destino = os.path.join(OUT_DIR, amostra)
        MV.processar(src, destino, params, log=print)
        BIB.add_som("Voz: " + nome, "/gerados/" + amostra,
                    tags=["voz-criada", nome], tipo="voz")
    return jsonify({"ok": True, "nome": nome})


@app.route("/api/clonar_voz", methods=["POST"])
def clonar_voz():
    """Clona a voz de um audio de referencia e fala um texto."""
    texto = (request.form.get("texto") or "").strip()
    nome_clone = (request.form.get("nome") or "clone").strip()
    idioma = request.form.get("idioma") or "pt"
    if not texto:
        return jsonify({"erro": "Escreva o texto para falar."}), 400
    if not MV.clonagem_disponivel():
        return jsonify({"erro": "Motor de clonagem (XTTS) nao instalado. "
                                "Abra a aba 'Motores IA' e clique em INSTALAR no "
                                "motor XTTS (Coqui) — ele instala sozinho."}), 503
    refs_salvas = AP.carregar_clones().get(nome_clone, [])
    ref_file = request.files.get("referencia")
    if ref_file:
        nome_ref = "ref_{}_{}.wav".format(nome_clone.replace(" ", "_"), _carimbo())
        ref_path = os.path.join(UP_DIR, nome_ref)
        ref_file.save(ref_path)
        # recorta o trecho escolhido pelo usuario, se informado
        try:
            ini = float(request.form.get("inicio") or 0)
            fim = request.form.get("fim")
            fim = float(fim) if fim not in (None, "", "0") else None
            if ini > 0 or fim:
                import voz_morph as VM
                cortado = ref_path.replace(".wav", "_corte.wav")
                VM.recortar(ref_path, cortado, ini, fim, log=print)
                ref_path = cortado
        except Exception as e:
            log("recorte falhou (usando audio inteiro): " + repr(e))
        refs_salvas = AP.adicionar_clone(nome_clone, [ref_path])
    # referencias EXTRAS por ETIQUETA de voz (Voz A/B): varias faixas da MESMA
    # pessoa. O XTTS aprende de todas juntas -> clone mais fiel e estavel.
    refs_extra = []
    refs_urls = request.form.get("refs_urls")
    if refs_urls:
        try:
            for u in json.loads(refs_urls):
                p = _resolver_local(u)
                if os.path.exists(p):
                    refs_extra.append(p)
        except Exception as e:
            log("refs_urls invalido: " + repr(e))
    todas = refs_extra + (refs_salvas or [])
    if not todas:
        return jsonify({"erro": "Envie um audio de referencia (6s-1min, voz limpa)."}), 400
    ref = todas if len(todas) > 1 else todas[0]
    nome = "clone_{}_{}.mp3".format(nome_clone.replace(" ", "_"), _carimbo())
    destino = os.path.join(OUT_DIR, nome)
    try:
        MV.gerar_clonado(texto, destino, ref, idioma=idioma, log=print)
        BIB.add_som("Voz clonada: " + nome_clone, "/gerados/" + nome,
                    tags=["voz-clonada", nome_clone], tipo="voz")
        ep = GEP.registrar("clonar_voz", texto, {"voz": nome_clone, "idioma": idioma, "referencias": float(len(todas))}, destino, log=log)
        return jsonify({"url": "/gerados/" + nome, "ep": ep})
    except Exception as e:
        log("clone erro: " + repr(e))
        return jsonify({"erro": "Falha na clonagem: {}".format(e)}), 500


@app.route("/api/clonar_local", methods=["POST"])
def clonar_local():
    """Clonagem por CONVERSAO DE TIMBRE (OpenVoice, ambiente isolado): gera a
    fala com o Piper do ORFEU e reescreve o timbre pra soar como o audio de
    referencia. E lento (baixa checkpoint na 1a vez), entao roda em background."""
    import motor_isolado as MI
    import shutil
    texto = (request.form.get("texto") or "").strip()
    if not texto:
        return jsonify({"ok": False, "msg": "Escreva o texto para falar."}), 400
    if not MI.disponivel("openvoice"):
        return jsonify({"ok": False, "msg": "OpenVoice nao instalado. Instale na aba Motores IA."}), 400
    ref_file = request.files.get("referencia")
    if not ref_file:
        return jsonify({"ok": False, "msg": "Envie um audio de referencia (a voz-alvo, 6s-1min)."}), 400
    ts = int(time.time())
    ref_path = os.path.join(UP_DIR, "ref_ov_{}.wav".format(ts))
    ref_file.save(ref_path)
    voz_base = request.form.get("voz_base") or "pt_BR-faber-medium"
    # gera a fala-base com o Piper (rapido, no ambiente principal)
    try:
        base_tmp = MV.sintetizar_piper(texto, voz_base, log=print)
        base_wav = os.path.join(UP_DIR, "base_ov_{}.wav".format(ts))
        shutil.copy(base_tmp, base_wav)
    except Exception as e:
        return jsonify({"ok": False, "msg": "Falha ao gerar a fala-base: {}".format(e)}), 500
    nome = "clone_ov_{}.wav".format(ts)
    saida = os.path.join(OUT_DIR, nome)

    def tarefa(log):
        ok, res = MI.rodar("openvoice", {"base": base_wav, "referencia": ref_path,
                                         "saida": saida}, timeout=3000, log=log)
        if ok and os.path.exists(res):
            url = "/gerados/" + os.path.basename(res)
            try:
                BIB.add_som("Voz clonada (OpenVoice)", url, tags=["voz-clonada", "openvoice"], tipo="voz")
            except Exception:
                pass
            try:
                from clone_learning_r31 import record_operation
                op=record_operation(os.path.join(DATA_ROOT,"dados_aprendizado","grafo_vozes"),"conversao","OpenVoice",res,[ref_path])
                log("Conversao registrada no grafo: "+op[:12])
            except Exception as exc:
                log("Grafo: conversao ainda nao registrada: "+type(exc).__name__)
            _job_estado["resultado"] = url
            log("PRONTO: " + url)
        else:
            log("FALHOU: " + str(res))

    if not _job_run(tarefa):
        return jsonify({"ok": False, "msg": "Ja tem um trabalho rodando."}), 400
    return jsonify({"ok": True, "msg": "Clonando com OpenVoice (converte timbre)..."})


@app.route("/api/clones")
def clones():
    return jsonify({"clones": AP.carregar_clones()})
    return jsonify({"vozes": VZ.listar()})


@app.route("/api/melhorar", methods=["POST"])
def melhorar():
    """Aplica um acabamento profissional (masterizar/vinil/natural/digital/limpar)."""
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    tipo = d.get("tipo", "")
    if not os.path.exists(src):
        return jsonify({"erro": "Som nao encontrado."}), 400
    if not isinstance(tipo, str) or tipo not in MV.ACABAMENTOS:
        return jsonify({"erro": "Acabamento invalido."}), 400
    formato = d.get("formato", "mp3")
    if formato not in ("wav", "flac", "mp3"):
        return jsonify({"erro": "Formato invalido: WAV, FLAC ou MP3."}), 400
    nome = "master_{}.{}".format(_carimbo(), formato)
    destino = os.path.join(OUT_DIR, nome)
    try:
        MV.masterizar(src, destino, tipo, log=print)
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        return jsonify({"erro": str(exc)}), 422
    BIB.add_som("Masterizado: " + tipo.split()[0], "/gerados/" + nome,
                tags=["masterizado", tipo.split()[0].lower()], tipo="master")
    ep = GEP.registrar("acabamento", os.path.basename(src), {"tipo": tipo, "formato": formato}, destino, log=log)
    return jsonify({"url": "/gerados/" + nome, "ep": ep, "formato": formato})


# ----------------------------------------------------------------- presets/pronuncia
@app.route("/api/pronuncia", methods=["POST"])
def pronuncia():
    d = request.json or {}
    AP.ensinar_pronuncia((d.get("escrito") or "").strip(), (d.get("falar") or "").strip())
    return jsonify({"ok": True})


# =====================================================================
# ============  v8 - CAMADA DE INTELIGENCIA (novos endpoints)  =========
# =====================================================================

@app.route("/api/v8/status")
def v8_status():
    """Diz o que da camada de inteligencia esta ativo/disponivel nesta maquina."""
    return jsonify({
        "dna_sonoro": bool(DNA and DNA.disponivel()),
        "banco_vetorial": bool(MEM),
        "vetorial_backend": MEM.backend_nome() if MEM else "-",
        "vetorial_total": MEM.total() if MEM else 0,
        "fila": bool(FILA),
        "cache": CACHE.estatisticas() if CACHE else None,
        "audio_brain": bool(BRAIN),
        "motor_limpa": bool(LIMPA),
        "motor_afina": bool(AFINA),
        "deepfilternet": bool(LIMPA and LIMPA.deepfilternet_ok()),
    })


# --------------------------------------------------- DNA SONORO
@app.route("/api/dna_sonoro", methods=["POST"])
def dna_sonoro():
    """Calcula o DNA SONORO universal de um audio da biblioteca/gerados e,
    de quebra, indexa o vetor no banco vetorial para busca por similaridade."""
    if not DNA:
        return jsonify({"erro": "Modulo de DNA Sonoro indisponivel."}), 500
    d = request.json or {}
    url = d.get("url", "")
    src = _resolver_local(url)
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400
    # cache: mesma origem = mesmo DNA
    ck = CACHE.chave("dna_sonoro", {}, src) if CACHE else None
    res = DNA.dna(src, log=print)
    if res.get("erro"):
        return jsonify(res), 400
    # persiste no card da biblioteca e indexa vetor
    try:
        BIB.set_dna(url, {k: res[k] for k in res if not k.startswith("_") and k != "campos"})
    except Exception:
        pass
    if MEM and res.get("_vetor"):
        nome = os.path.basename(url)
        MEM.indexar(url, res["_vetor"], nome=nome, tipo=res.get("tipo_provavel", "som"))
    res["resumo"] = DNA.resumo_curto(res)
    return jsonify(res)


# --------------------------------------------------- DICIONARIO DE COMANDOS (tags)
@app.route("/api/tags")
def tags_catalogo():
    """Catalogo completo de comandos/meta-tags (estilo Suno) pra mostrar na tela."""
    if not TAGS:
        return jsonify({"erro": "Dicionario de tags indisponivel."}), 500
    return jsonify(TAGS.catalogo())


@app.route("/api/tags/reconhecer", methods=["POST"])
def tags_reconhecer():
    """Acha as tags usadas numa letra/texto (conhecidas, desconhecidas, parenteses)."""
    if not TAGS:
        return jsonify({"conhecidas": [], "desconhecidas": [], "parenteses": 0})
    d = request.json or {}
    return jsonify(TAGS.reconhecer(_txt(d.get("texto", ""))))


# --------------------------------------------------- APRENDER DE UM AUDIO
@app.route("/api/aprender", methods=["POST"])
def aprender_de_audio():
    """Analisa TUDO de um audio e devolve os 'cards' do que aprendeu (ritmo,
    sonoridade, volume, ambiencia, voz, emocao) pro usuario marcar 👍/👎."""
    if not (DNA and APR):
        return jsonify({"erro": "Modulo de aprendizado/DNA indisponivel."}), 500
    d = request.json or {}
    url = d.get("url", "")
    src = _resolver_local(url)
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400
    res = DNA.dna(src, log=print)
    if res.get("erro"):
        return jsonify(res), 400
    res["resumo"] = DNA.resumo_curto(res)
    # compara com o que JA sabe (sons parecidos ja indexados)
    parecidos = []
    if MEM and res.get("_vetor"):
        try:
            MEM.indexar(url, res["_vetor"], nome=os.path.basename(url),
                        tipo=res.get("tipo_provavel", "som"))
            r = MEM.buscar_por_vetor(res["_vetor"], k=4, excluir_url=url)
            parecidos = r.get("resultados", r) if isinstance(r, dict) else r
        except Exception as e:
            log("similares falhou: " + repr(e))
    registro = APR.aprender(url, res, similares=parecidos)
    # APRENDER POR CAMADAS (Demucs) — opcional e LENTO (~30-60s)
    if d.get("camadas"):
        try:
            registro["cards"] = _aprender_camadas(src) + registro["cards"]
            registro["camadas"] = True
        except Exception as e:
            log("aprender camadas falhou: " + repr(e))
            registro["camadas_erro"] = str(e)
    return jsonify(registro)


def _aprender_camadas(src):
    """Separa o audio em camadas (Demucs) e analisa CADA uma -> cards por camada
    (Voz, Bateria, Baixo...). E o 'quebra em camadas e aprende de cada' do plano."""
    import sys
    import demucs.separate  # noqa: garante que o Demucs existe
    saida = os.path.join(OUT_DIR, "aprstems_" + str(int(time.time())))
    os.makedirs(saida, exist_ok=True)
    disp = ["-d", "cuda"] if MV.tem_cuda() else ["-d", "cpu"]
    subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "-o", saida,
                    "--mp3"] + disp + [src], check=True)
    cards = []
    for raiz, _dirs, arqs in os.walk(saida):
        for a in sorted(arqs):
            if a.endswith(".mp3"):
                dd = DNA.dna(os.path.join(raiz, a), log=print)
                if not dd.get("erro"):
                    cards.append(APR.cards_de_camada(os.path.splitext(a)[0], dd))
    return cards


@app.route("/api/aprender/feedback", methods=["POST"])
def aprender_feedback():
    """👍/👎 num card aprendido -> alimenta o perfil de gosto do usuario."""
    if not APR:
        return jsonify({"erro": "Modulo de aprendizado indisponivel."}), 500
    d = request.json or {}
    r = APR.feedback(d.get("id", ""), d.get("cat", d.get("id", "")),
                     bool(d.get("positivo")), perfil=d.get("perfil"),
                     titulo=d.get("titulo", ""))
    return jsonify({"ok": True, "estado": r})


@app.route("/api/gostos")
def gostos_route():
    """Perfil de gosto atual (favoritos + presets aprendidos com 👍)."""
    if not APR:
        return jsonify({"favoritos": [], "presets": {}})
    return jsonify(APR.gostos())


@app.route("/api/aprender/tags", methods=["POST"])
def aprender_tags_route():
    """Detecta as TAGS/comandos numa letra de referencia -> cards pra 👍/👎.
    Os 👍 (via /api/aprender/feedback) viram as tags favoritas do usuario."""
    if not APR:
        return jsonify({"cards": []})
    d = request.json or {}
    return jsonify({"cards": APR.cards_de_tags(d.get("texto", ""))})


@app.route("/api/tags_favoritas")
def tags_favoritas_route():
    """As tags que o usuario mais curtiu (pra sugerir/inserir rapido no Compositor)."""
    if not APR:
        return jsonify({"tags": []})
    return jsonify({"tags": APR.tags_favoritas()})


# --------------------------------------------------- BUSCA POR SIMILARIDADE
@app.route("/api/similares", methods=["POST"])
def similares():
    """Acha sons parecidos com um item ja indexado (por vetor de DNA)."""
    if not MEM:
        return jsonify({"erro": "Banco vetorial indisponivel."}), 500
    d = request.json or {}
    url = d.get("url", "")
    k = int(d.get("k", 8))
    r = MEM.buscar_por_url(url, k=k)
    if isinstance(r, dict) and r.get("erro"):
        return jsonify(r), 400
    return jsonify(r)


@app.route("/api/misturar_sons", methods=["POST"])
def misturar_sons():
    """'Crie algo entre este e aquele': acha o item mais parecido com a media
    dos DNAs de dois audios. (Nao gera audio novo - honesto.)"""
    if not MEM:
        return jsonify({"erro": "Banco vetorial indisponivel."}), 500
    d = request.json or {}
    r = MEM.misturar(d.get("url_a", ""), d.get("url_b", ""), float(d.get("peso_a", 0.5)))
    if r.get("erro"):
        return jsonify(r), 400
    return jsonify(r)


@app.route("/api/vetorial_status")
def vetorial_status():
    if not MEM:
        return jsonify({"erro": "indisponivel"}), 500
    return jsonify({"total": MEM.total(), "backend": MEM.backend_nome()})


# --------------------------------------------------- AUDIO BRAIN
@app.route("/api/brain", methods=["POST"])
def brain():
    """Interpreta um pedido em linguagem natural e devolve um PLANO (nao executa)."""
    if not BRAIN:
        return jsonify({"erro": "Audio Brain indisponivel."}), 500
    d = request.json or {}
    plano = BRAIN.interpretar(_txt(d.get("pedido", "")))
    if plano.get("erro"):
        return jsonify(plano), 400
    plano["explicacao"] = BRAIN.explicar(plano)
    return jsonify(plano)


# --------------------------------------------------- FILA DE TAREFAS
@app.route("/api/fila")
def fila_listar():
    if not FILA:
        return jsonify({"jobs": []})
    return jsonify({"jobs": FILA.listar()})


@app.route("/api/fila/status")
def fila_status():
    if not FILA:
        return jsonify({"erro": "Fila indisponivel."}), 500
    return jsonify(FILA.status(request.args.get("id", "")))


@app.route("/api/fila/cancelar", methods=["POST"])
def fila_cancelar():
    if not FILA:
        return jsonify({"erro": "Fila indisponivel."}), 500
    d = request.json or {}
    return jsonify(FILA.cancelar(d.get("id", "")))


@app.route("/api/fila/limpar", methods=["POST"])
def fila_limpar():
    if not FILA:
        return jsonify({"erro": "Fila indisponivel."}), 500
    return jsonify({"removidos": FILA.limpar_concluidos()})


# --------------------------------------------------- MOTOR LIMPA (async)
@app.route("/api/limpa/opcoes")
def limpa_opcoes():
    if not LIMPA:
        return jsonify({"opcoes": []})
    return jsonify({"opcoes": LIMPA.opcoes()})


@app.route("/api/limpa", methods=["POST"])
def limpa():
    """Enfileira uma limpeza/restauracao. Retorna o id do job (nao bloqueia)."""
    if not LIMPA or not FILA:
        return jsonify({"erro": "Motor LIMPA ou fila indisponivel."}), 500
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    tipo = d.get("tipo", "voz_limpa")
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400

    def tarefa(ctx, src=src, tipo=tipo):
        nome = "limpo_{}_{}.mp3".format(tipo, _carimbo())
        destino = os.path.join(OUT_DIR, nome)
        LIMPA.limpar(src, destino, tipo, ctx=ctx, log=print)
        BIB.add_som("Limpo: " + tipo, "/gerados/" + nome,
                    tags=["limpo", tipo], tipo="som")
        return {"url": "/gerados/" + nome}

    jid = FILA.enfileirar("LIMPA: " + tipo, tarefa)
    return jsonify({"job": jid})


# --------------------------------------------------- MOTOR AFINA (async)
@app.route("/api/afina/opcoes")
def afina_opcoes():
    if not AFINA:
        return jsonify({"harmonias": []})
    return jsonify({"harmonias": AFINA.opcoes_harmonia()})


@app.route("/api/afina/harmonia", methods=["POST"])
def afina_harmonia():
    """Gera vozes de harmonia a partir de um vocal (async)."""
    if not AFINA or not FILA:
        return jsonify({"erro": "Motor AFINA ou fila indisponivel."}), 500
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    tipo = d.get("tipo", "terca_quinta")
    vol = float(d.get("volume_harmonia", 0.6))
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400

    def tarefa(ctx, src=src, tipo=tipo, vol=vol):
        nome = "harmonia_{}_{}.mp3".format(tipo, _carimbo())
        destino = os.path.join(OUT_DIR, nome)
        AFINA.harmonizar(src, destino, tipo=tipo, volume_harmonia=vol, ctx=ctx, log=print)
        BIB.add_som("Harmonia: " + tipo, "/gerados/" + nome,
                    tags=["harmonia", "afina"], tipo="voz")
        return {"url": "/gerados/" + nome}

    jid = FILA.enfileirar("AFINA harmonia: " + tipo, tarefa)
    return jsonify({"job": jid})


@app.route("/api/afina/afinar", methods=["POST"])
def afina_afinar():
    """Auto-tune honesto por analise de f0 (async)."""
    if not AFINA or not FILA:
        return jsonify({"erro": "Motor AFINA ou fila indisponivel."}), 500
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    # 10/11/2026 (auditoria): a tela manda 0-100 e o motor espera 0-1; com 70
    # a correcao era multiplicada por 70 e a voz ia parar fora da escala.
    forca = _num(d.get("forca", 0.7), 0.7)
    if forca > 1.0:
        forca = forca / 100.0
    forca = max(0.0, min(1.0, forca))
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400

    def tarefa(ctx, src=src, forca=forca):
        nome = "afinado_{}.mp3".format(_carimbo())
        destino = os.path.join(OUT_DIR, nome)
        r = AFINA.afinacao_pro(src, destino, forca=forca, ctx=ctx, log=print)
        if r.get("erro"):
            raise RuntimeError(r["erro"])
        BIB.add_som("Afinado", "/gerados/" + nome, tags=["afinado", "afina"], tipo="voz")
        return {"url": "/gerados/" + nome,
                "correcao_semitons": r.get("correcao_semitons"),
                "escala_detectada": r.get("escala_detectada")}

    jid = FILA.enfileirar("AFINA auto-tune", tarefa)
    return jsonify({"job": jid})


# --------------------------------------------------- CACHE
@app.route("/api/cache/stats")
def cache_stats():
    if not CACHE:
        return jsonify({"erro": "indisponivel"}), 500
    return jsonify(CACHE.estatisticas())


@app.route("/api/cache/limpar", methods=["POST"])
def cache_limpar():
    if not CACHE:
        return jsonify({"erro": "indisponivel"}), 500
    CACHE.limpar()
    return jsonify({"ok": True})


# --------------------------------------------------- GERADOR DE VIDEO (async)
@app.route("/api/video/opcoes")
def video_opcoes():
    if not VIDEO:
        return jsonify({"erro": "Motor de video indisponivel."}), 500
    return jsonify(VIDEO.opcoes())


@app.route("/api/video_letra", methods=["POST"])
def video_com_letra():
    """16/11/2026 (V9): video com a capa e a LETRA sincronizada com o canto."""
    if not FILA:
        return jsonify({"erro": "Fila indisponivel."}), 500
    d = request.json or {}
    src = _resolver_local(_txt(d.get("url")))
    letra = _txt(d.get("letra")).strip()
    if not src:
        return jsonify({"erro": "Audio nao encontrado."}), 400
    if not letra:
        return jsonify({"erro": "Essa musica nao tem letra guardada."}), 400
    capa = _resolver_local(_txt(d.get("capa"))) or None
    formato = _txt(d.get("formato")) or "16:9"

    def tarefa(ctx, src=src, letra=letra, capa=capa, formato=formato):
        import video_letra as VL
        nome = "video_letra_{}.mp4".format(_carimbo())
        destino = os.path.join(OUT_DIR, nome)
        if ctx:
            ctx.progresso(10, "Achando onde a voz canta...")
        VL.gerar(src, letra, destino, capa=capa, formato=formato, log=print)
        BIB.add_som("Video com letra", "/gerados/" + nome, tags=["video", "letra"], tipo="video")
        return {"url": "/gerados/" + nome}

    jid = FILA.enfileirar("Video com letra", tarefa)
    return jsonify({"job": jid})


@app.route("/api/video_letra_manual", methods=["POST"])
def video_letra_manual():
    if not FILA:return jsonify({"erro":"Fila indisponível."}),503
    d=request.json or {};url=_txt(d.get('url'));src=_resolver_local(url)
    from pathlib import Path
    rel=url.removeprefix('/gerados/')
    base=Path(OUT_DIR).resolve()
    if not url.startswith('/gerados/') or not rel or '\\' in rel or any(x in ('','.','..') or x.startswith('.') for x in rel.split('/')) or not src or not os.path.isfile(src) or Path(src).resolve()!=(base/rel).resolve() or not Path(src).resolve().is_relative_to(base):return jsonify({'erro':'Selecione áudio local da biblioteca.'}),400
    try:
        import video_letra as VL
        plano=VL.validar_manual(src,d.get('cues'),d.get('formato'),d.get('resolucao'),d.get('fps'),d.get('fundo'),d.get('cor'),d.get('sem_audio'))
    except (ValueError,TypeError,RuntimeError,OSError) as e:return jsonify({'erro':str(e)}),422
    def tarefa(ctx):
        nome='video_letra_manual_{}.mp4'.format(_carimbo());destino=os.path.join(OUT_DIR,nome)
        if ctx:ctx.progresso(5,'Preparando quadros de marcações manuais')
        try:proof=VL.gerar_manual(src,plano,destino,ctx.progresso if ctx else None)
        except Exception:
            if os.path.isfile(destino):os.unlink(destino)
            raise
        BIB.add_som('Vídeo com letra manual','/gerados/'+nome,tags=['video','letra','manual'],tipo='video')
        return {'url':'/gerados/'+nome,**proof}
    return jsonify({'job':FILA.enfileirar('Vídeo de karaokê manual',tarefa),'plan':plano})

@app.route("/api/video", methods=["POST"])
def video_gerar():
    """Monta um MP4 (waveform/barras/imagem + legenda) a partir de um audio.
    Roda como job na fila (renderizar video leva alguns segundos)."""
    if not VIDEO or not FILA:
        return jsonify({"erro": "Motor de video ou fila indisponivel."}), 500
    d = request.json or {}
    src = _resolver_local(d.get("url", ""))
    if not os.path.exists(src):
        return jsonify({"erro": "Audio nao encontrado."}), 400
    estilo = d.get("estilo", "onda_rgb")
    formato = d.get("formato", "16:9")
    cor = d.get("cor", "azul_neon")
    texto = d.get("texto", "")
    imagem = _resolver_local(d.get("imagem", "")) if d.get("imagem") else None
    if imagem and not os.path.exists(imagem):
        imagem = None

    def tarefa(ctx, src=src, estilo=estilo, formato=formato, cor=cor,
               texto=texto, imagem=imagem):
        nome = "video_{}_{}.mp4".format(estilo, _carimbo())
        destino = os.path.join(OUT_DIR, nome)
        VIDEO.gerar(src, destino, estilo=estilo, formato=formato, cor=cor,
                    imagem=imagem, texto=texto, ctx=ctx, log=print)
        BIB.add_som("Video: " + estilo, "/gerados/" + nome,
                    tags=["video", estilo], tipo="video")
        return {"url": "/gerados/" + nome}

    jid = FILA.enfileirar("Video: " + estilo, tarefa)
    return jsonify({"job": jid})


# 01/12/2026: AGENDA do Orquestrador de verdade (agenda_orfeu.py): fluxo de nós + quando; roda numa linha de fundo
@app.route("/api/agenda", methods=["GET", "POST"])
def agenda_rota():
    import agenda_orfeu as AG
    if request.method == "GET":
        return jsonify({"tarefas": AG.listar()})
    d = request.get_json(force=True) or {}
    fluxo = d.get("fluxo") if isinstance(d.get("fluxo"), dict) else {}
    if not fluxo.get("nos"):
        return jsonify({"erro": "O fluxo de nós está vazio: monte o fluxo antes de agendar."}), 400
    quando = d.get("quando") if d.get("quando") in ("agora", "ao_ligar", "horario", "diario") else "agora"
    return jsonify(AG.criar(fluxo, quando, _txt(d.get("hora"))[:5] or None, _txt(d.get("nome"))))


@app.route("/api/agenda/apagar", methods=["POST"])
def agenda_apagar():
    import agenda_orfeu as AG
    AG.apagar(_txt((request.get_json(force=True) or {}).get("id")))
    return jsonify({"ok": True})


try:
    import agenda_orfeu as _AG
    _AG.ligar(app, _resolver_local)
except Exception as _e:
    print("agenda nao ligou:", repr(_e))


# Editor musical multifaixa: reaproveita os motores reais.
from editor_musical import registrar as registrar_editor
def _editor_separar(url):
    with app.test_request_context("/api/extrair_url", method="POST", json={"url":url}):
        resp=app.make_response(extrair_url())
        return resp.get_json() or {}
registrar_editor(app, _resolver_local, OUT_DIR, MV._ffmpeg,
                 _editor_separar, lambda d:_ace_edicao(d,"repaint"), BIB.add_som)

# Bateria de escuta local (sem ajuste de pesos)
from treino_local import registrar as registrar_treino
def _treino_ligar_ace(checkpoint):
    if _ace_vivo():
        return
    with app.test_request_context("/api/ligar_musica", method="POST"):
        resp=app.make_response(ligar_musica())
        if resp.status_code >= 400:
            raise RuntimeError((resp.get_json() or {}).get("erro","ACE-Step indisponível"))
    for _ in range(180):
        checkpoint("Aguardando ACE-Step ficar online")
        if _ace_vivo():
            return
        time.sleep(2)
    raise RuntimeError("ACE-Step não ficou online; verifique Motores IA.")

def _treino_cover(audio,letra,idioma):
    if not _ace_vivo():
        raise RuntimeError("ACE-Step não está online.")
    result=_ace_gerar({"task_type":"cover","src_audio_path":audio,
        "prompt":"faithful musical cover, preserve the original rhythm and melody",
        "lyrics":letra,"vocal_language":idioma,"audio_format":"mp3",
        "batch_size":1,"audio_cover_strength":0.85},timeout=900)
    path=_resolver_local(result.get("url"))
    if not path:
        raise RuntimeError("ACE-Step não devolveu um arquivo.")
    return path

def _treino_prova_cover(audio,letra,idioma,ref,prompt,duration):
    result=_ace_gerar({"task_type":"cover","src_audio_path":audio,"reference_audio_path":ref,
        "prompt":prompt,"lyrics":letra,"vocal_language":idioma,"audio_format":"mp3",
        "duration":duration,"batch_size":1,"audio_cover_strength":0.85,"thinking":False},timeout=900)
    path=_resolver_local(result.get("url"))
    if not path:raise RuntimeError("ACE-Step não devolveu uma candidata.")
    return path

def _treino_biblioteca(nome, registro):
    # The old library renders file labels as HTML; strip markup from imported names.
    import re
    nome=re.sub(r'[<>&"\']', '', nome)[:120]
    for key, rotulo, tipo in (("referencia","Referência","voz"),
                              ("clone","Clone falado","voz"),
                              ("cover","Cover","musica")):
        f=registro.get(key)
        if f and os.path.isfile(os.path.join(OUT_DIR,f)):
            BIB.add_som(f"{rotulo}: {nome}", "/gerados/"+f,
                        tags=["treinamento",registro.get("idioma","?"),key],tipo=tipo)

registrar_treino(app, os.path.join(DATA_ROOT, "dados_aprendizado"), OUT_DIR,
                 cover_fn=_treino_cover, prepare_cover=_treino_ligar_ace,
                 library_fn=_treino_biblioteca,prova_cover=_treino_prova_cover)

from qualidade_sonora import registrar as registrar_qualidade
registrar_qualidade(app, _resolver_local, OUT_DIR, MV._ffmpeg, BIB.add_som, data_root=DATA_ROOT)

from extensao_musical import registrar as registrar_extensao
def _gerar_extensao(contexto, inicio, fim, estilo, letra, lado):
    if not _ace_vivo():
        raise RuntimeError("ACE-Step indisponível. Ligue o motor de música.")
    direcao = "Create a musical introduction" if lado == "inicio" else "Continue the song naturally"
    corpo = {"task_type":"repaint","src_audio_path":str(contexto),
             "repainting_start":inicio,"repainting_end":fim,"audio_format":"wav",
             "prompt":direcao+". Match the adjacent melody, rhythm and instrumentation. "+estilo,
             "lyrics":TAGS.traduzir_tags(letra) if TAGS else letra,
             "batch_size":1,"thinking":False}
    r = _ace_gerar(corpo,timeout=900)
    p = _resolver_local(r.get("url"))
    if not p:
        raise RuntimeError("ACE-Step não devolveu uma candidata.")
    return p
registrar_extensao(app, OUT_DIR, MV._ffmpeg, _gerar_extensao, BIB.add_som)

from arranjo import registrar as registrar_arranjo
registrar_arranjo(app, OUT_DIR, MV._ffmpeg, BIB.add_som)

from midi_studio import registrar as registrar_midi_studio
registrar_midi_studio(app, OUT_DIR, BIB.add_som)

from loops_studio import registrar as registrar_loops
registrar_loops(app, OUT_DIR, MV._ffmpeg, BIB.add_som)

from sessao_local import registrar as registrar_sessao
registrar_sessao(app, os.path.join(DATA_ROOT, "dados_aprendizado"), OUT_DIR)

from smr_studio import registrar as registrar_smr
registrar_smr(app, OUT_DIR, os.path.join(DATA_ROOT, 'dados_aprendizado'), MV._ffmpeg, BIB.add_som)

if __name__ == "__main__":
    import webbrowser
    print("ORFEU rodando em http://127.0.0.1:7860")
    try:
        webbrowser.open("http://127.0.0.1:7860")
    except Exception:
        pass
    app.run(host="127.0.0.1", port=7860, debug=False)
