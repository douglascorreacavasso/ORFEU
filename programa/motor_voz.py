# -*- coding: utf-8 -*-
"""
motor_voz.py  (V2)
------------------
Novidades da V2:
  - Detecta GPU NVIDIA (CUDA) automaticamente e acelera Piper e clonagem.
  - AMBIENCIAS/ESTILOS de saida (Propaganda/Radio, Podcast, Cinematico, Sussurro, Telefone...).
  - Modo ROTEIRO: varias vozes/personagens num unico audio (para propaganda, dialogos).
  - Continua com efeitos reais (tom/energia/velocidade/volume) e export WAV/MP3.
  - Clonagem de voz (XTTS) integrada, tambem com CUDA quando disponivel.
"""

import os
import wave
import tempfile
import subprocess

APP_DIR = os.path.dirname(os.path.abspath(__file__))
VOZES_DIR = os.path.join(APP_DIR, "vozes")
CLONES_DIR = os.path.join(APP_DIR, "vozes_clonadas")
os.makedirs(VOZES_DIR, exist_ok=True)
os.makedirs(CLONES_DIR, exist_ok=True)

VOZES_PRONTAS = [
    {"chave": "pt_BR-faber-medium",  "nome": "Faber - PT-BR (masculina, clara)"},
    {"chave": "pt_BR-edresson-low",  "nome": "Edresson - PT-BR (masculina)"},
    {"chave": "en_US-lessac-medium", "nome": "Lessac - Ingles (feminina)"},
    {"chave": "en_US-ryan-high",     "nome": "Ryan - Ingles (masculina, HQ)"},
    {"chave": "en_GB-alba-medium",   "nome": "Alba - Ingles UK (feminina)"},
]

# Ambiencias = cadeia extra de ffmpeg aplicada no fim, dando "cara" ao audio.
AMBIENCIAS = {
    "Nenhum": "",
    "Propaganda / Radio": "highpass=f=100,lowpass=f=9000,acompressor=threshold=-16dB:ratio=4:attack=3:release=60,treble=g=3,volume=1.35",
    "Podcast (limpo)": "highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=100,volume=1.1",
    "Cinematico (grave/eco)": "bass=g=4,aecho=0.8:0.88:60:0.4",
    "Sussurro / intimo": "volume=0.75,lowpass=f=6500,aecho=0.6:0.6:18:0.2",
    "Telefone / retro": "highpass=f=400,highpass=f=400,lowpass=f=3400,lowpass=f=3400,lowpass=f=3400,volume=1.3",
    "Estadio / eco grande": "aecho=0.8:0.9:120:0.5,treble=g=2",
}

_cache_piper = {}
_cache_xtts = None


# ---------------------------------------------------------------- GPU
def tem_cuda():
    try:
        import torch
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def info_dispositivo():
    if tem_cuda():
        try:
            import torch
            return "GPU (CUDA): " + torch.cuda.get_device_name(0)
        except Exception:
            return "GPU (CUDA)"
    return "CPU"


# ---------------------------------------------------------------- FFMPEG
def _ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _sample_rate(wav_path):
    with wave.open(wav_path, "rb") as w:
        return w.getframerate()


# ---------------------------------------------------------------- PIPER
def caminho_modelo(chave):
    return os.path.join(VOZES_DIR, chave + ".onnx")


def voz_instalada(chave):
    modelo = caminho_modelo(chave)
    try:
        return all(os.path.isfile(p) and os.path.getsize(p) > 0
                   for p in (modelo, modelo + ".json"))
    except OSError:
        return False


def voz_piper_alternativa(chave):
    """Escolhe voz instalada da mesma língua, sem baixar nem trocar de idioma."""
    lingua = chave.split("-")[0].split("_")[0].lower()
    candidatos = [v["chave"] for v in VOZES_PRONTAS]
    try:
        candidatos += sorted(n[:-5] for n in os.listdir(VOZES_DIR) if n.endswith(".onnx"))
    except OSError:
        pass
    for alt in dict.fromkeys(candidatos):
        if (alt != chave and alt.split("-")[0].split("_")[0].lower() == lingua
                and voz_instalada(alt)):
            return alt
    return None


def baixar_voz(chave, log=print):
    from pathlib import Path
    from piper import download_voices
    log("Baixando voz '{}'... (so na 1a vez)".format(chave))
    download_voices.download_voice(chave, Path(VOZES_DIR))
    log("Voz '{}' pronta.".format(chave))


def _carregar_piper(chave, log=print):
    if chave in _cache_piper:
        return _cache_piper[chave]
    from piper import PiperVoice
    if not voz_instalada(chave):
        alternativa = voz_piper_alternativa(chave)
        if alternativa:
            log("Modelo '{}' ausente; usando '{}'.".format(chave, alternativa))
            return _carregar_piper(alternativa, log)
        baixar_voz(chave, log)
    usar_cuda = tem_cuda()
    try:
        voz = PiperVoice.load(caminho_modelo(chave), use_cuda=usar_cuda)
        if usar_cuda:
            log("Voz rodando na GPU (CUDA).")
    except Exception as e:
        # onnxruntime-gpu pode nao estar disponivel; cai pra CPU
        log("GPU indisponivel para a voz, usando CPU ({}).".format(e))
        voz = PiperVoice.load(caminho_modelo(chave), use_cuda=False)
    _cache_piper[chave] = voz
    return voz


def _velocidade_para_length_scale(velocidade):
    v = max(0, min(100, velocidade))
    return round(1.40 - (v / 100.0) * 0.70, 3)


def sintetizar_piper(texto, chave, velocidade=50, expressividade=50, log=print):
    from piper import SynthesisConfig
    voz = _carregar_piper(chave, log)
    cfg = SynthesisConfig(
        length_scale=_velocidade_para_length_scale(velocidade),
        noise_scale=round(0.4 + (expressividade / 100.0) * 0.9, 3),
        noise_w_scale=round(0.4 + (expressividade / 100.0) * 0.9, 3),
        normalize_audio=True,
    )
    out = os.path.join(tempfile.gettempdir(), "_voz_cru_{}.wav".format(abs(hash(texto)) % 100000))
    with wave.open(out, "wb") as wf:
        voz.synthesize_wav(texto, wf, syn_config=cfg)
    return out


# ---------------------------------------------------------------- EFEITOS
def _montar_filtro(sr, tom, energia, volume, ambiente="Nenhum"):
    partes = []
    if tom and abs(tom) > 0.01:
        f = 2 ** (tom / 12.0)
        partes.append("asetrate={}*{:.6f}".format(sr, f))
        partes.append("aresample={}".format(sr))
        partes.append("atempo={:.6f}".format(1.0 / f))

    e = (energia - 50) / 50.0
    partes.append("acompressor=threshold=-18dB:ratio=3:attack=5:release=80")
    if e > 0:
        partes.append("treble=g={:.2f}".format(e * 4.0))
    elif e < 0:
        partes.append("lowpass=f={}".format(int(max(3000, 8000 + e * 3000))))
    partes.append("volume={:.3f}".format(max(0.05, (1.0 + e * 0.25) * (volume / 100.0))))

    amb = AMBIENCIAS.get(ambiente, "")
    if amb:
        partes.append(amb)
    return ",".join(partes)


def aplicar_efeitos(wav_entrada, destino, tom=0, energia=50, volume=100,
                    ambiente="Nenhum", forcar_padrao=False, log=print):
    sr = _sample_rate(wav_entrada)
    filtro = _montar_filtro(sr, tom, energia, volume, ambiente)
    ff = _ffmpeg()
    os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
    saida_args = []
    if forcar_padrao:  # padroniza p/ juntar no roteiro (22050 mono)
        saida_args += ["-ar", "22050", "-ac", "1"]
    if destino.lower().endswith(".mp3"):
        saida_args += ["-codec:a", "libmp3lame", "-q:a", "2"]
    cmd = [ff, "-y", "-i", wav_entrada, "-af", filtro] + saida_args + [destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(destino):
        log("Erro ffmpeg: " + (r.stderr[-300:] if r.stderr else "?"))
        import shutil
        shutil.copy(wav_entrada, destino)
    return destino


def gerar(texto, destino, chave, tom=0, energia=50, velocidade=50,
          volume=100, expressividade=50, ambiente="Nenhum", log=print):
    # respeita as pausas do texto ('...', quebras de linha, [2s]...)
    cru = sintetizar_texto_pausado(
        texto, lambda t: sintetizar_piper(t, chave, velocidade, expressividade, log), log)
    return aplicar_efeitos(cru, destino, tom, energia, volume, ambiente, log=log)


# ------------------------------------------------ EDICAO MANUAL (Laboratorio)
def cadeia_efeitos(p, sr=44100):
    """
    Monta a cadeia de efeitos a partir dos controles que o usuario mexe na mao.
    p = {tom, veloc, corpo, presenca, brilho, eco, coro, distorcao, volume}
    """
    partes = []
    # 10/11/2026 (bateria de estresse): valores estranhos (texto, vazio, inf,
    # gigantes) derrubavam a funcao, e tom acima de 12 gerava atempo < 0,5,
    # que o FFmpeg recusa ("Result too large"). Agora tudo e numero finito e
    # limitado, e o atempo e dividido em etapas dentro de 0,5..2.
    def _n(v, padrao, lo=-1000.0, hi=1000.0):
        try:
            x = float(v)
        except Exception:
            return padrao
        if x != x or x in (float("inf"), float("-inf")):
            return padrao
        return max(lo, min(hi, x))

    def _atempo(fator):
        out = []
        while fator < 0.5:
            out.append("atempo=0.5")
            fator /= 0.5
        while fator > 2.0:
            out.append("atempo=2.0")
            fator /= 2.0
        out.append("atempo={:.6f}".format(fator))
        return out

    faixas = {"tom": (-24, 24), "veloc": (25, 400), "corpo": (-30, 30), "presenca": (-30, 30),
              "brilho": (-30, 30), "compressor": (0, 100), "gate": (0, 200), "volume": (0, 400)}

    class _P(dict):
        def get(self, k, padrao=0):
            lo, hi = faixas.get(k, (-1000, 200))
            return _n(dict.get(self, k, padrao), padrao, lo, hi)
    p = _P(p if isinstance(p, dict) else {})
    tom = max(-24.0, min(24.0, p.get("tom", 0)))
    if abs(tom) > 0.01:
        f = 2 ** (tom / 12.0)
        partes += ["aresample={}".format(sr), "asetrate={}*{:.6f}".format(sr, f),
                   "aresample={}".format(sr)] + _atempo(1.0 / f)
    vel = float(p.get("veloc", 100)) / 100.0
    if abs(vel - 1.0) > 0.01:
        partes.append("atempo={:.3f}".format(max(0.5, min(2.0, vel))))
    corpo = float(p.get("corpo", 0))
    if abs(corpo) > 0.01:
        partes.append("bass=g={:.2f}:f=160:w=1.0".format(corpo))  # 10/11: grave+ era fraco (so 100 Hz estreito)
    pres = float(p.get("presenca", 0))
    if abs(pres) > 0.01:
        partes.append("equalizer=f=2500:t=q:w=1.4:g={:.2f}".format(pres))
    brilho = float(p.get("brilho", 0))
    if abs(brilho) > 0.01:
        partes.append("treble=g={:.2f}".format(brilho))
    eco = float(p.get("eco", 0))
    if eco > 0:
        partes.append("aecho=0.8:0.9:{}:{:.2f}".format(int(30 + eco * 1.6), max(0.01, min(0.8, eco / 120.0))))
    coro = float(p.get("coro", 0))
    if coro > 0:
        partes.append("chorus=0.6:0.9:50:0.4:0.25:{:.2f}".format(0.2 + coro / 150.0))
    dist = float(p.get("distorcao", 0))
    if dist > 0:
        partes.append("volume={:.2f}".format(1.0 + dist / 40.0))
        partes.append("asoftclip=type=tanh")
    rev = float(p.get("reverb", 0))
    if rev > 0:
        partes.append("aecho=0.8:0.9:{}:{:.2f}".format(int(50 + rev * 2), max(0.01, min(0.7, rev / 140.0))))
    dly = float(p.get("delay", 0))
    if dly > 0:
        partes.append("aecho=0.7:0.6:{}:{:.2f}".format(int(200 + dly * 4), max(0.01, min(0.6, dly / 160.0))))
    if float(p.get("phaser", 0)) > 0:
        partes.append("aphaser=in_gain=0.6")
    if float(p.get("flanger", 0)) > 0:
        partes.append("flanger")
    # 01/12/2026: EQ visual de 6 bandas do Laboratorio (ganho em dB por banda) e compressor com todos os controles
    eq6 = dict.get(p, "eq6")
    if isinstance(eq6, (list, tuple)):
        for f_hz, g in zip((80, 220, 1200, 3500, 6000, 12000), eq6):
            g = _n(g, 0.0, -15.0, 15.0)
            if abs(g) >= 0.3:
                partes.append("equalizer=f={}:t=q:w=1.0:g={:.2f}".format(f_hz, g))
    ca = dict.get(p, "comp_avancado")
    if isinstance(ca, dict):
        partes.append("acompressor=threshold={:.1f}dB:ratio={:.2f}:attack={:.2f}:release={:.1f}:makeup={:.2f}:knee={:.2f}:mix={:.2f}".format(
            _n(ca.get("threshold"), -20, -60, 0), _n(ca.get("ratio"), 4, 1, 20), _n(ca.get("attack"), 10, 0.01, 2000),
            _n(ca.get("release"), 150, 0.01, 9000), _n(ca.get("makeup"), 1, 1, 64), _n(ca.get("knee"), 2.8, 1, 8), _n(ca.get("mix"), 1, 0, 1)))
    comp = float(p.get("compressor", 0))
    if comp > 0:
        partes.append("acompressor=threshold={}dB:ratio={:.1f}:attack=5:release=100".format(
            int(-10 - comp / 5), 2 + comp / 25.0))
    gate = float(p.get("gate", 0))
    if gate > 0:
        partes.append("agate=threshold={:.4f}:ratio=2".format(max(0.001, gate / 500.0)))
    sat = float(p.get("saturacao", 0))
    if sat > 0:
        partes.append("volume={:.2f}".format(1.0 + sat / 60.0))
        partes.append("asoftclip=type=atan")
    vol = float(p.get("volume", 100)) / 100.0
    partes.append("volume={:.3f}".format(max(0.05, vol)))
    return ",".join(partes) if partes else "anull"


def processar(src, destino, p, log=print):
    """Aplica a cadeia de efeitos manual num som existente."""
    ff = _ffmpeg()
    filtro = cadeia_efeitos(p)
    cmd = [ff, "-y", "-i", src, "-af", filtro]
    if destino.lower().endswith(".mp3"):
        cmd += ["-codec:a", "libmp3lame", "-q:a", "2"]
    cmd += [destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(destino):
        log("Erro na edicao: " + (r.stderr[-250:] if r.stderr else "?"))
        # 10/11/2026: antes devolvia o caminho mesmo com o FFmpeg falhando e a
        # tela tocava um arquivo que nao existia. Agora o erro aparece.
        raise RuntimeError("O FFmpeg recusou esses ajustes: " +
                           ((r.stderr or "").strip().splitlines() or ["?"])[-1][:160])
    return destino


# ------------------------------------------------ IMPORTAR QUALQUER FORMATO
def normalizar(entrada, destino=None, log=print):
    """
    Aceita QUALQUER formato (mp3, wav, opus, m4a, flac, mp4, mkv, mov, webm...).
    Extrai/converte o audio (descarta video) para um WAV limpo 44.1k estereo.
    """
    if destino is None:
        destino = os.path.join(tempfile.gettempdir(), "_norm.wav")
    ff = _ffmpeg()
    cmd = [ff, "-y", "-i", entrada, "-vn", "-ac", "2", "-ar", "44100", destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("Erro ao importar: " + (r.stderr[-250:] if r.stderr else "?"))
        raise RuntimeError("Formato de arquivo nao pode ser lido.")
    return destino


# ------------------------------------------------ ACABAMENTOS (masterizacao pro)
ACABAMENTOS = {
    "Masterizar (alto e limpo)":
        "highpass=f=25,acompressor=threshold=-16dB:ratio=3:attack=5:release=120,"
        "loudnorm=I=-11:TP=-1.0:LRA=11,alimiter=limit=0.95",
    "Vinil / analogico (quente)":
        "highpass=f=45,lowpass=f=12000,vibrato=f=3:d=0.02,"
        "acompressor=threshold=-18dB:ratio=2.5,bass=g=2,volume=1.05",
    "Natural / caloroso":
        "equalizer=f=300:t=q:w=1:g=2,equalizer=f=4000:t=q:w=2:g=-2,loudnorm=I=-14:TP=-1.5",
    "Digital / brilhante":
        "treble=g=4,equalizer=f=8000:t=q:w=2:g=3,loudnorm=I=-12:TP=-1.0",
    "Limpar ruido":
        "afftdn=nf=-25,highpass=f=60,lowpass=f=15000,loudnorm=I=-14",
    "Voz de radio (clara)":
        "highpass=f=100,acompressor=threshold=-18dB:ratio=4,treble=g=2,loudnorm=I=-13:TP=-1.0",
}


def masterizar(src, destino, tipo, log=print):
    """Aplica um acabamento profissional (loudnorm, denoise, vinil, etc.)."""
    ff = _ffmpeg()
    filtro = ACABAMENTOS.get(tipo)
    if not filtro:
        raise RuntimeError("Acabamento desconhecido.")
    cmd = [ff, "-y", "-i", src, "-af", filtro, "-codec:a", "libmp3lame", "-q:a", "0", destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("Erro na masterizacao: " + (r.stderr[-250:] if r.stderr else "?"))
    return destino


# ------------------------------------------------ LINHA DE INTENSIDADE (entonacao)
def _duracao(path):
    ff = _ffmpeg()
    r = subprocess.run([ff, "-i", path], capture_output=True, text=True)
    for linha in (r.stderr or "").splitlines():
        if "Duration:" in linha:
            try:
                hms = linha.split("Duration:")[1].split(",")[0].strip()
                h, m, s = hms.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            except Exception:
                pass
    return 0.0


def aplicar_envelope(src, destino, pontos, log=print):
    """
    Aplica uma curva de intensidade ao longo do tempo (entonacao).
    pontos: [[x(0..1), intensidade(0..100)], ...] em ordem de tempo.
    Intensidade 0..100 vira ganho linear ~0.3..2.0.
    """
    dur = _duracao(src) or 1.0
    pts = sorted([(max(0.0, min(1.0, float(x))) * dur, 0.4 + (float(i) / 100.0) * 1.2)
                  for x, i in pontos], key=lambda p: p[0])
    if not pts:
        return src
    if pts[0][0] > 0:
        pts.insert(0, (0.0, pts[0][1]))
    if pts[-1][0] < dur:
        pts.append((dur, pts[-1][1]))

    # expressao piecewise-linear em t
    expr = "{:.3f}".format(pts[-1][1])  # valor final (fallback)
    for j in range(len(pts) - 1, 0, -1):
        t0, g0 = pts[j - 1]
        t1, g1 = pts[j]
        if t1 - t0 < 1e-4:
            continue
        seg = "({:.3f}+({:.3f})*(t-{:.3f})/{:.3f})".format(g0, g1 - g0, t0, t1 - t0)
        expr = "if(lt(t,{:.3f}),{},{})".format(t1, seg, expr)

    ff = _ffmpeg()
    cmd = [ff, "-y", "-i", src, "-af", "volume=eval=frame:volume='{}'".format(expr)]
    if destino.lower().endswith(".mp3"):
        cmd += ["-codec:a", "libmp3lame", "-q:a", "2"]
    cmd += [destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("Erro no envelope: " + (r.stderr[-250:] if r.stderr else "?"))
        return src
    return destino


# ---------------------------------------------------------------- ROTEIRO (multi-voz)
def dividir_em_pausas(texto):
    """Quebra o texto em segmentos + a PAUSA (em segundos) que vem depois de cada
    um. Assim o usuario controla o tempo de leitura:
      - reticencias '...' ou '…'  -> pausa curta (0.35s)
      - quebra de linha            -> pausa media (0.5s)
      - '|'  (barra)               -> pausa por barra (0.6s cada)
      - marcador explicito [2s]    -> exatamente 2 segundos
    Retorna lista de (texto_segmento, pausa_depois)."""
    import re
    texto = (texto or "").replace("…", "...")
    partes = re.split(r'(\[\d+(?:\.\d+)?s\]|\n+|\|+|\.{3,})', texto)
    segs, buff = [], ""
    for p in partes:
        if not p:
            continue
        m = re.fullmatch(r'\[(\d+(?:\.\d+)?)s\]', p)
        if m:
            segs.append((buff.strip(), float(m.group(1)))); buff = ""
        elif re.fullmatch(r'\n+', p):
            segs.append((buff.strip(), 0.5)); buff = ""
        elif re.fullmatch(r'\|+', p):
            segs.append((buff.strip(), 0.6 * len(p))); buff = ""
        elif re.fullmatch(r'\.{3,}', p):
            segs.append((buff.strip() + ".", 0.35)); buff = ""   # mantem 1 ponto p/ entonacao
        else:
            buff += p
    if buff.strip():
        segs.append((buff.strip(), 0.0))
    return segs


def sintetizar_texto_pausado(texto, synth_seg, log=print):
    """Sintetiza o texto RESPEITANDO as pausas: gera cada segmento com synth_seg
    (uma funcao texto->wav) e emenda tudo com silencios reais no meio.
    Se nao houver pausa nenhuma, usa o caminho normal (1 sintese so)."""
    # 10/11/2026 (auditoria): numeros, R$, horas, datas, %, ordinais, siglas e
    # abreviacoes viram palavras faladas ANTES da sintese (texto_pt.preparar).
    try:
        import texto_pt as _TPT
        _prep = _TPT.preparar
    except Exception:
        _prep = lambda s: s
    segs = [(_prep(t) if t else t, pa) for t, pa in dividir_em_pausas(texto)]
    tem_pausa = any(pa > 0 for _, pa in segs)
    if not tem_pausa:
        return synth_seg(_prep(texto))
    ff = _ffmpeg()
    tmp = tempfile.gettempdir()
    partes = []
    for i, (t, pausa) in enumerate(segs):
        if t:
            w = synth_seg(t)
            std = os.path.join(tmp, "_segp_{}.wav".format(i))
            subprocess.run([ff, "-y", "-i", w, "-ar", "22050", "-ac", "1", std],
                           capture_output=True)
            partes.append(std)
        if pausa > 0:
            partes.append(_silencio(pausa))
    if not partes:
        return synth_seg(texto)
    lista = os.path.join(tmp, "_pausa_concat.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for w in partes:
            f.write("file '{}'\n".format(w.replace("\\", "/")))
    out = os.path.join(tmp, "_texto_pausado.wav")
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista,
                    "-ar", "22050", "-ac", "1", out], capture_output=True)
    return out


def _silencio(dur=0.4):
    ff = _ffmpeg()
    out = os.path.join(tempfile.gettempdir(), "_sil.wav")
    subprocess.run([ff, "-y", "-f", "lavfi", "-i",
                    "anullsrc=r=22050:cl=mono", "-t", str(dur), out],
                   capture_output=True)
    return out


def gerar_dublagem(falas, destino, gap=0.5, ambiente="Nenhum", motor="xtts", log=print):
    """DUBLAGEM multi-voz REAL: cada fala tem SUA voz e seu texto; a IA gera uma
    por uma e junta com uma pausa (gap) entre elas.
      falas: [{"voz": "Craig Gutsy"|"pt_BR-faber-medium", "texto": "..."}]
      motor: 'xtts' (pronuncia correta + vozes distintas) ou 'piper' (rapido).
    Respeita as pausas DENTRO de cada fala ('...', [2s]) tambem."""
    ff = _ffmpeg()
    tmp = tempfile.gettempdir()
    sil = _silencio(gap)
    usa_xtts = (motor == "xtts") and clonagem_disponivel()
    tts = _carregar_xtts(log) if usa_xtts else None
    partes = []
    for i, f in enumerate(falas):
        texto = (f.get("texto") or "").strip()
        if not texto:
            continue
        voz = f.get("voz") or ("Craig Gutsy" if usa_xtts else "pt_BR-faber-medium")
        if usa_xtts:
            voz = escolher_speaker_xtts(tts, voz, log)
            def _seg(t, _voz=voz):
                o = os.path.join(tmp, "_dubseg.wav")
                tts.tts_to_file(text=t, speaker=_voz, language="pt", file_path=o)
                return o
        else:
            chave = voz if voz.startswith(("pt_", "en_")) else "pt_BR-faber-medium"
            def _seg(t, _chave=chave):
                return sintetizar_piper(t, _chave, 50, 50, log)
        cru = sintetizar_texto_pausado(texto, _seg, log)
        seg = os.path.join(tmp, "_dub_{}.wav".format(i))
        subprocess.run([ff, "-y", "-i", cru, "-ar", "22050", "-ac", "1", seg],
                       capture_output=True)
        partes.append(seg)
        partes.append(sil)   # pausa entre falas
    if not partes:
        raise RuntimeError("Nenhuma fala com texto.")
    partes = partes[:-1]  # tira a pausa final
    lista = os.path.join(tmp, "_dub_concat.txt")
    with open(lista, "w", encoding="utf-8") as fp:
        for w in partes:
            fp.write("file '{}'\n".format(w.replace("\\", "/")))
    junto = os.path.join(tmp, "_dub_junto.wav")
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista,
                    "-ar", "22050", "-ac", "1", junto], capture_output=True)
    return aplicar_efeitos(junto, destino, 0, 50, 100, ambiente, log=log)


def gerar_roteiro(linhas, destino, resolver_preset, ambiente="Nenhum",
                  pausa=0.4, log=print):
    """
    linhas: lista de (nome_voz_ou_preset, texto).
    resolver_preset(nome) -> dict {chave, tom, energia, veloc, volume, expr} ou None.
    Junta tudo num unico audio (bom p/ propaganda com narrador + personagens).
    """
    ff = _ffmpeg()
    partes_wav = []
    sil = _silencio(pausa)
    tmp = tempfile.gettempdir()
    for i, (nome, texto) in enumerate(linhas):
        cfg = resolver_preset(nome) or {}
        chave = cfg.get("chave") or VOZES_PRONTAS[cfg.get("voz_idx", 0)]["chave"]
        log("[{}] {}: {}".format(i + 1, nome, texto[:40]))
        cru = sintetizar_piper(texto, chave, cfg.get("veloc", 50),
                               cfg.get("expr", 50), log)
        linha_wav = os.path.join(tmp, "_linha_{}.wav".format(i))
        aplicar_efeitos(cru, linha_wav, cfg.get("tom", 0), cfg.get("energia", 55),
                        cfg.get("volume", 100), "Nenhum", forcar_padrao=True, log=log)
        partes_wav.append(linha_wav)
        if i < len(linhas) - 1:
            partes_wav.append(sil)

    lista = os.path.join(tmp, "_concat.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for w in partes_wav:
            f.write("file '{}'\n".format(w.replace("\\", "/")))

    juntado = os.path.join(tmp, "_roteiro_junto.wav")
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista,
                    "-ar", "22050", "-ac", "1", juntado], capture_output=True)
    # aplica ambiencia no conjunto todo
    return aplicar_efeitos(juntado, destino, 0, 50, 100, ambiente, log=log)


# ---------------------------------------------------------------- CLONAGEM
def clonagem_disponivel():
    try:
        import TTS  # noqa
        return True
    except Exception:
        return False


def xtts_modelo_local():
    if _cache_xtts is not None:
        return True
    pasta = os.path.join(os.environ.get("TTS_HOME", r"E:\MODELOS_AI\coqui"), "tts",
                         "tts_models--multilingual--multi-dataset--xtts_v2")
    try:
        return all(os.path.isfile(os.path.join(pasta, n)) and os.path.getsize(os.path.join(pasta, n)) > 0
                   for n in ("model.pth", "config.json"))
    except OSError:
        return False


def _carregar_xtts(log=print):
    global _cache_xtts
    if _cache_xtts is not None:
        return _cache_xtts
    # 10/11/2026: modelo no E: (nao lota o C:) e sem pergunta escondida.
    # O Coqui perguntava "[y/n]" da licenca CPML num terminal que o app nao tem
    # -> input() dava EOF e a clonagem NUNCA funcionava. A aceitacao fica
    # registrada pelo proprio Coqui em tos_agreed.txt na pasta do modelo
    # (so e criada quando o Douglas aceita a licenca).
    os.environ.setdefault("TTS_HOME", r"E:\MODELOS_AI\coqui")
    pasta = os.path.join(os.environ["TTS_HOME"], "tts",
                         "tts_models--multilingual--multi-dataset--xtts_v2")
    if not os.path.exists(os.path.join(pasta, "tos_agreed.txt")) \
            and os.environ.get("COQUI_TOS_AGREED") != "1":
        raise RuntimeError(
            "A clonagem usa o XTTS, que exige aceitar a licenca gratuita CPML "
            "(uso nao comercial). Ela ainda nao foi aceita neste PC.")
    from TTS.api import TTS as _TTS
    disp = "cuda" if tem_cuda() else "cpu"
    log("Carregando motor de clonagem em {}...".format(disp.upper()))
    if os.path.exists(os.path.join(pasta, "model.pth")):
        # carrega DIRETO da pasta: pelo nome, o Coqui compara a config com a da
        # internet e, se mudou, apaga e baixa tudo de novo (1,9 GB) - provavel
        # causa do modelo "sumido" em 10/11/2026.
        _cache_xtts = _TTS(model_path=pasta, config_path=os.path.join(pasta, "config.json")).to(disp)
    else:
        _cache_xtts = _TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(disp)
    return _cache_xtts


def vozes_xtts():
    """Vozes PRONTAS do XTTS (embutidas, nao precisam de referencia). Rotuladas
    por genero pro usuario. O XTTS pronuncia portugues MUITO melhor que o Piper
    (ex.: 'molhadas' sai certo, com o 'lh')."""
    return [
        {"chave": "Ana Florence",   "nome": "Ana - PT (feminina, clara)",   "genero": "f"},
        {"chave": "Tammy Grit",     "nome": "Tammy - (feminina, jovem)",    "genero": "f"},
        {"chave": "Craig Gutsy",    "nome": "Craig - (masculina, firme)",   "genero": "m"},
        {"chave": "Damien Black",   "nome": "Damien - (masculina, grave)",  "genero": "m"},
    ]


def _xtts_velocidade(velocidade):
    """0-100 da tela -> fator do XTTS (50 = normal; 0 = 0,6x; 100 = 1,5x)."""
    try:
        v = float(velocidade)
    except Exception:
        v = 50.0
    v = max(0.0, min(100.0, v))
    return 0.6 + (v / 100.0) * 0.9


def _cortar_alucinacao(wav, texto, log=print):
    """10/11/2026 (auditoria): com texto curto ("Silêncio.") o XTTS as vezes
    repete a fala ou emenda sons ate 6 s. Corta no ultimo silencio antes do
    limite plausivel para o tamanho do texto."""
    try:
        import numpy as np
        import soundfile as sf
        y, sr = sf.read(wav)
        letras = len([c for c in texto if c.isalnum()])
        limite = 0.16 * letras + 1.0
        if len(y) / sr <= limite:
            return wav
        mono = y if y.ndim == 1 else y.mean(1)
        jan = int(0.02 * sr)
        e = np.array([np.sqrt((mono[i:i + jan] ** 2).mean()) for i in range(0, len(mono) - jan, jan)])
        lim_j = int(limite / 0.02)
        thr = e.max() * 0.05
        corte = lim_j
        for j in range(min(lim_j, len(e) - 1), int(lim_j * 0.5), -1):
            if e[j] < thr:
                corte = j
                break
        n = corte * jan
        fade = min(int(0.03 * sr), n)
        z = mono[:n].copy()
        z[-fade:] *= np.linspace(1, 0, fade)
        sf.write(wav, z, sr)
        log("XTTS: cortei repeticao/sobra ({:.1f}s -> {:.1f}s)".format(len(y) / sr, n / sr))
    except Exception as e:
        log("corte de sobra falhou: {}".format(e))
    return wav


# 15/11/2026 (retorno do Douglas nos 100 audios do HIPNO-LAB): em 23 de 100 o
# XTTS leu o PONTO FINAL em voz alta ("ponto", "ponto-i", "ponto-com"). A
# correcao que funcionou la: falar FRASE POR FRASE, sem a pontuacao final, e
# juntar pedacos de 1-2 palavras com o seguinte (pedaco curto inventa som).
VOZ_XTTS_FEMININA = "Nova Hogarth"     # melhor nota do Douglas (0,93 em 5 audios)
VOZ_XTTS_MASCULINA = "Craig Gutsy"


def _frases_xtts(t):
    import re as _re
    partes = [p.strip() for p in _re.split(r"(?<=[.!?…])\s+", (t or "").strip()) if p.strip()]
    limpo = []
    for p in partes:
        p = p.rstrip(".…:; ").strip()
        if limpo and len(limpo[-1].split()) < 3:
            # junta com o anterior; "?" e "!" ficam (a entonacao de pergunta importa)
            limpo[-1] = limpo[-1] + (" " if limpo[-1][-1:] in "?!" else ", ") + p
        else:
            limpo.append(p)
    if len(limpo) >= 2 and len(limpo[-1].split()) < 3:
        ult = limpo.pop()
        limpo[-1] = limpo[-1] + (" " if limpo[-1][-1:] in "?!" else ", ") + ult
    return [p for p in limpo if p]


def _xtts_frase_a_frase(sintetiza_uma, t, log=print):
    """sintetiza_uma(frase, caminho) -> grava wav. Junta as frases com 0,3 s."""
    frases = _frases_xtts(t)
    tmp = tempfile.gettempdir()
    if len(frases) <= 1:
        out = os.path.join(tmp, "_xtts_f0.wav")
        sintetiza_uma(frases[0] if frases else t, out)
        return _cortar_alucinacao(out, frases[0] if frases else t, log)
    import numpy as np
    import soundfile as sf
    pedacos, sr = [], 24000
    for i, f in enumerate(frases):
        p = os.path.join(tmp, "_xtts_f{}.wav".format(i))
        sintetiza_uma(f, p)
        _cortar_alucinacao(p, f, log)
        y, sr = sf.read(p)
        pedacos += [y if y.ndim == 1 else y.mean(1), np.zeros(int(0.3 * sr))]
    out = os.path.join(tmp, "_xtts_frases.wav")
    sf.write(out, np.concatenate(pedacos[:-1]), sr)
    return out


def escolher_speaker_xtts(tts, speaker, log=print):
    """Troca apenas speaker ausente; erros de síntese/GPU não são mascarados."""
    disponiveis = list(getattr(tts, "speakers", []) or [])
    if disponiveis and speaker not in disponiveis:
        alt = disponiveis[0]
        log("voz '{}' indisponivel, usando '{}'".format(speaker, alt))
        return alt
    return speaker


def gerar_locucao_xtts(texto, destino, speaker=VOZ_XTTS_FEMININA, idioma="pt",
                       tom=0, energia=50, volume=100, ambiente="Nenhum", velocidade=50, log=print):
    """Locucao de ALTA QUALIDADE com XTTS usando uma voz EMBUTIDA (sem precisar
    de audio de referencia). Resolve a pronuncia ruim do Piper no portugues."""
    tts = _carregar_xtts(log)
    escolhido = escolher_speaker_xtts(tts, speaker, log)
    fator = _xtts_velocidade(velocidade)   # antes a velocidade era ignorada

    def _uma(frase, out):
        tts.tts_to_file(text=frase, speaker=escolhido, language=idioma, file_path=out, speed=fator)

    def _seg(t):
        return _xtts_frase_a_frase(_uma, t, log)

    # respeita as pausas do texto ('...', quebras de linha, [2s]...)
    cru = sintetizar_texto_pausado(texto, _seg, log)
    return aplicar_efeitos(cru, destino, tom, energia, volume, ambiente, log=log)


def gerar_clonado(texto, destino, referencia_wav, idioma="pt",
                  tom=0, energia=50, volume=100, ambiente="Nenhum", log=print):
    tts = _carregar_xtts(log)
    if (idioma or "pt").startswith("pt"):
        try:
            import texto_pt as _TPT
            texto = _TPT.preparar(texto)
        except Exception:
            pass
    # frase por frase, sem pontuacao final (mesma correcao do "ponto" lido em voz alta)
    def _uma(frase, out):
        tts.tts_to_file(text=frase, speaker_wav=referencia_wav, language=idioma, file_path=out)
    cru = _xtts_frase_a_frase(_uma, texto, log)
    return aplicar_efeitos(cru, destino, tom, energia, volume, ambiente, log=log)
