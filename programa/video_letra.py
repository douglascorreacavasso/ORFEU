# -*- coding: utf-8 -*-
"""
video_letra.py - VIDEO COM A LETRA sincronizada (16/11/2026, V9).

Capa da musica no fundo + a linha que esta sendo cantada em destaque + a
proxima linha menor embaixo. Sem modelo: o Orfeu acha os trechos em que ha voz
(energia na faixa de voz do componente harmonico) e distribui as linhas da letra
nesses trechos pelo numero de silabas de cada linha.
"""
import os
import re
import tempfile
import subprocess


def _silabas(linha):
    return max(1, len(re.findall(r"[aeiouáéíóúâêôãõày]+", linha.lower())))


def linhas_da_letra(letra):
    out = []
    for l in (letra or "").splitlines():
        l = l.strip()
        if l and not (l.startswith("[") and l.endswith("]")):
            out.append(re.sub(r"\[[^\]]*\]", "", l).strip())
    return [l for l in out if l]


def trechos_com_voz(cam, min_dur=0.6):
    """[(ini, fim)] em segundos onde parece haver voz cantando."""
    import numpy as np
    import librosa
    import scipy.signal as ss
    y, sr = librosa.load(cam, sr=16000, mono=True)
    harm, _ = librosa.effects.hpss(y)
    sos = ss.butter(4, [250, 3500], btype="band", fs=sr, output="sos")
    v = ss.sosfilt(sos, harm)
    hop = 320
    e = librosa.feature.rms(y=v, frame_length=1024, hop_length=hop)[0]
    e = ss.medfilt(e, 15)
    limiar = np.percentile(e, 45)
    ativo = e > limiar
    trechos, ini = [], None
    for i, a in enumerate(ativo):
        t = i * hop / sr
        if a and ini is None:
            ini = t
        elif not a and ini is not None:
            if t - ini >= min_dur:
                trechos.append([ini, t])
            ini = None
    if ini is not None:
        trechos.append([ini, len(y) / sr])
    # junta buracos curtos (respiracao)
    juntos = []
    for a, b in trechos:
        if juntos and a - juntos[-1][1] < 0.5:
            juntos[-1][1] = b
        else:
            juntos.append([a, b])
    return juntos, len(y) / sr


def sincronizar_por_silabas(letra, cam):
    """02/12/2026: separa a VOZ (sem instrumentos) e acha os NÚCLEOS DE SÍLABA (picos de energia da voz que têm tom,
    o mesmo passo 1 do 4º pilar, conta própria). A linha i começa no núcleo que corresponde à fração de sílabas já
    cantadas antes dela. Antes a energia vinha da música inteira e o instrumento empurrava a letra para fora do tempo."""
    import numpy as np
    import librosa
    import analise_musica as AN
    import pilar4_ouvir as P4
    linhas = linhas_da_letra(letra)
    if not linhas:
        return []
    faixas, sr = AN._separar(cam)
    voz = librosa.resample(faixas["vocals"], orig_sr=sr, target_sr=P4.SR).astype(np.float32)
    nuc = list(P4.nucleos(voz))
    dur = len(voz) / P4.SR
    if len(nuc) < len(linhas):
        return None
    pesos = [_silabas(l) for l in linhas]
    tot = float(sum(pesos))
    out, acc = [], 0
    n = len(nuc)
    for i, (l, p) in enumerate(zip(linhas, pesos)):
        a = min(n - 1, int(round(acc / tot * n)))
        b = min(n - 1, max(a, int(round((acc + p) / tot * n)) - 1))
        ini = max(0.0, nuc[a] - 0.15)
        fim = nuc[b] + 0.35
        out.append([ini, fim, l])
        acc += p
    for i in range(len(out) - 1):                   # a linha fica na tela até a próxima começar (sem buraco curto)
        if out[i + 1][0] - out[i][1] < 1.0:
            out[i][1] = out[i + 1][0]
    out[-1][1] = min(dur, max(out[-1][1], out[-1][0] + 1.0))
    return [tuple(x) for x in out]


def sincronizar(letra, cam):
    """Distribui as linhas pelo tempo cantado. Devolve [(ini, fim, linha)].
    02/12: primeiro tenta pelas sílabas da voz separada; se não der, usa o jeito antigo (energia da música inteira)."""
    try:
        r = sincronizar_por_silabas(letra, cam)
        if r:
            return r
    except Exception as e:
        print("sincronia por sílabas falhou, uso a antiga:", repr(e)[:120])
    return sincronizar_antigo(letra, cam)


def sincronizar_antigo(letra, cam):
    """Distribui as linhas pelo tempo cantado. Devolve [(ini, fim, linha)]."""
    linhas = linhas_da_letra(letra)
    if not linhas:
        return []
    trechos, dur = trechos_com_voz(cam)
    if not trechos:
        trechos = [[0.0, dur]]
    total = sum(b - a for a, b in trechos)
    pesos = [_silabas(l) for l in linhas]
    soma = float(sum(pesos))
    # mapa: tempo "cantado" acumulado -> tempo real
    def real(tc):
        acc = 0.0
        for a, b in trechos:
            if tc <= acc + (b - a):
                return a + (tc - acc)
            acc += b - a
        return trechos[-1][1]
    out, tc = [], 0.0
    for l, p in zip(linhas, pesos):
        d = total * p / soma
        out.append((real(tc), real(tc + d), l))
        tc += d
    return out


def _quadro(capa, linha, proxima, W, H, destino):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    if capa and os.path.exists(capa):
        fundo = Image.open(capa).convert("RGB")
        lado = max(W, H)
        fundo = fundo.resize((lado, lado)).crop(((lado - W) // 2, (lado - H) // 2, (lado - W) // 2 + W, (lado - H) // 2 + H))
        fundo = fundo.filter(ImageFilter.GaussianBlur(6))
    else:
        fundo = Image.new("RGB", (W, H), (14, 11, 20))
    d = ImageDraw.Draw(fundo, "RGBA")
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 90))
    if capa and os.path.exists(capa):
        mini = Image.open(capa).convert("RGB").resize((int(H * 0.42), int(H * 0.42)))
        fundo.paste(mini, ((W - mini.width) // 2, int(H * 0.08)))
    fp = next((p for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf") if os.path.exists(p)), None)
    def fonte(t):
        try:
            return ImageFont.truetype(fp, t) if fp else ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()
    def escreve(txt, y, tam, cor):
        if not txt:
            return
        f = fonte(tam)
        while d.textlength(txt, font=f) > W * 0.92 and tam > 14:
            tam -= 2
            f = fonte(tam)
        x = (W - d.textlength(txt, font=f)) / 2
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            d.text((x + dx, y + dy), txt, font=f, fill=(0, 0, 0, 200))
        d.text((x, y), txt, font=f, fill=cor)
    escreve(linha, int(H * 0.62), int(H * 0.065), (255, 255, 255, 255))
    escreve(proxima, int(H * 0.75), int(H * 0.04), (220, 220, 220, 170))
    fundo.save(destino)


def gerar(cam_audio, letra, destino, capa=None, formato="16:9", log=print):
    import motor_voz as MV
    W, H = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1080, 1080)}.get(formato, (1280, 720))
    sinc = sincronizar(letra, cam_audio)
    tmp = tempfile.mkdtemp(prefix="orfeu_vletra_")
    partes, t = [], 0.0
    import soundfile as sf
    dur_total = sf.info(cam_audio).duration if cam_audio.lower().endswith(".wav") else None
    if dur_total is None:
        import librosa
        dur_total = librosa.get_duration(path=cam_audio)
    eventos = [(0.0, "", sinc[0][2] if sinc else "")]
    for i, (a, b, l) in enumerate(sinc):
        prox = sinc[i + 1][2] if i + 1 < len(sinc) else ""
        eventos.append((a, l, prox))
        eventos.append((b, "", prox))
    eventos.sort(key=lambda e: e[0])
    lista = os.path.join(tmp, "lista.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for i, (ini, l, prox) in enumerate(eventos):
            fim = eventos[i + 1][0] if i + 1 < len(eventos) else dur_total
            if fim - ini <= 0.01:
                continue
            q = os.path.join(tmp, "q%04d.png" % i)
            _quadro(capa, l, prox, W, H, q)
            f.write("file '{}'\nduration {:.3f}\n".format(q.replace("\\", "/"), fim - ini))
        f.write("file '{}'\n".format(q.replace("\\", "/")))
    ff = MV._ffmpeg()
    r = subprocess.run([ff, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista, "-i", cam_audio,
                        "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", destino], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("video com letra falhou: " + (r.stderr or "")[-300:])
    return destino, sinc
