# -*- coding: utf-8 -*-
"""
anuncio.py - pilar 3 do Orfeu: ANUNCIO que vende a partir de um texto (16/11/2026).

1. acha os PONTOS DE VENDA no texto (preco, oferta, urgencia, gratis, marca,
   verbo de chamada, a chamada final) e da a cada trecho um nivel de ENFASE;
2. fala trecho por trecho (XTTS, sem ponto final): trecho forte sai mais alto,
   um pouco mais agudo e mais devagar; pausa curta antes da chamada final;
3. poe uma TRILHA de fundo que BAIXA sozinha quando a voz fala (ducking) e
   termina com o volume de anuncio de radio (-14 LUFS).

Os pesos das pistas de venda sao variaveis no grafo do Orfeu (GEP) e mudam com
o joinha do Douglas: o que funcionou ganha peso, o que nao funcionou perde.
"""
import os
import re
import json
import tempfile
import subprocess
import unicodedata

LIMIAR_FORTE = 0.3   # trecho com enfase >= isto sai com forca

PESOS_PADRAO = {
    "preco": 1.0,          # R$, reais, centavos, "por apenas"
    "desconto": 1.0,       # % off, desconto, metade do preco, promocao
    "urgencia": 0.9,       # hoje, agora, so ate, ultimos, corra
    "gratis": 1.0,         # gratis, de graca, brinde, frete gratis
    "exclusivo": 0.6,      # exclusivo, so aqui, inedito
    "chamada": 0.8,        # venha, ligue, compre, aproveite, acesse, garanta
    "beneficio": 0.4,      # o melhor, qualidade, garantia, rapido, facil (sozinho nao basta para enfase)
    "final": 0.7,          # a ultima frase costuma ser a chamada
    "exclamacao": 0.3,
}

_PISTAS = {
    "preco": r"\br\$|\breais?\b|\bcentavos?\b|\bpor apenas\b|\bpre[cç]o\b|\bpague\b|\bparcel|\bvezes sem juros",
    "desconto": r"\d+\s?%|\bpor cento\b|\bdesconto|\bpromo[cç]|\boferta|\bmetade do pre[cç]o|\bqueima|\bliquida|\bblack friday",
    "urgencia": r"\bhoje\b|\bagora\b|\bs[oó] at[eé]\b|\b[uú]ltim[oa]s?\b|\bcorra\b|\bn[aã]o perca\b|\bs[oó] nest[ae]\b|\benquanto durar|\bacaba\b|\bimperd[ií]vel",
    "gratis": r"\bgr[aá]tis\b|\bgratuit|\bde gra[cç]a\b|\bbrinde\b|\bfrete gr[aá]tis\b|\bganhe\b|\bpor nossa conta\b|\bsem custo\b|\bsem compromisso\b|\bsem car[eê]ncia\b|\bsem taxa|\bsem anuidade\b|\bsem juros\b",
    "exclusivo": r"\bexclusiv|\bs[oó] aqui\b|\bin[eé]dit|\b[uú]nic[oa]\b|\blan[cç]amento",
    "chamada": r"^\s*(venha|ligue|compre|aproveite|acesse|garanta|pe[cç]a|corra|visite|chame|baixe|inscreva|reserve|experimente)\b",
    "beneficio": r"\bo melhor\b|\ba melhor\b|\bqualidade\b|\bgarantia\b|\br[aá]pido\b|\bf[aá]cil\b|\bsabor\b|\bquentinh|\bnovidade",
}


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def trechos(texto):
    """Divide em trechos falaveis: frases e, dentro delas, partes separadas por virgula
    quando a frase e longa (enfase por trecho, nao a frase toda)."""
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+|\n+", (texto or "").strip()) if f.strip()]
    out = []
    for f in frases:
        partes = [p.strip() for p in re.split(r",\s+", f)] if len(f.split()) > 14 else [f]
        for p in partes:
            if p:
                out.append(p)
    return out


def pontuar(texto, pesos=None):
    """Devolve [{texto, enfase 0..1, pistas[], final}] para cada trecho."""
    pesos = dict(PESOS_PADRAO, **(pesos or {}))
    ts = trechos(texto)
    res = []
    for i, t in enumerate(ts):
        low = t.lower()
        pistas, s = [], 0.0
        for nome, rx in _PISTAS.items():
            if re.search(rx, low) or re.search(rx, _sem_acento(low)):
                pistas.append(nome)
                s += pesos.get(nome, 0.5)
        final = (i == len(ts) - 1)
        if final and len(ts) > 1:
            pistas.append("final")
            s += pesos["final"]
        if t.endswith("!"):
            pistas.append("exclamacao")
            s += pesos["exclamacao"]
        res.append({"texto": t, "enfase": round(min(1.0, s / 1.6), 2), "pistas": pistas, "final": final})
    return res


def _ff():
    import motor_voz as MV
    return MV._ffmpeg()


def _tratar_trecho(wav, enfase, saida, ff):
    """Trecho forte: +ate 3 dB, +ate 0,6 semitom (presenca), compressao leve."""
    ganho_db = 2.0 + 2.5 * enfase      # medido 16/11: 3 dB*enfase saia so 0,9-1,3 dB acima (o XTTS varia o volume)
    st = 0.6 * enfase
    f = 2 ** (st / 12.0)
    filtro = "volume={:.2f}dB".format(ganho_db)
    if st > 0.05:
        filtro = "asetrate=24000*{f:.5f},aresample=24000,atempo={t:.5f},".format(f=f, t=1.0 / f) + filtro
    filtro += ",equalizer=f=3000:t=q:w=1.2:g={:.1f}".format(2.0 * enfase)
    subprocess.run([ff, "-y", "-v", "error", "-i", wav, "-af", filtro, "-ar", "24000", "-ac", "1", saida], capture_output=True)
    return saida


def falar(texto, destino_wav, voz="Nova Hogarth", velocidade=50, pesos=None, log=print):
    """Gera a voz do anuncio com enfase por trecho. Devolve (wav, plano)."""
    import numpy as np
    import soundfile as sf
    import motor_voz as MV
    import texto_pt as TPT
    plano = pontuar(texto, pesos)
    tts = MV._carregar_xtts(log)
    base = MV._xtts_velocidade(velocidade)
    ff = _ff()
    tmp = tempfile.gettempdir()
    partes, sr = [], 24000
    for i, tr in enumerate(plano):
        frase = TPT.preparar(tr["texto"]).rstrip(".…:; ").strip()
        if not frase:
            continue
        vel = base * (1.0 - 0.10 * tr["enfase"])          # trecho forte: um pouco mais devagar
        p = os.path.join(tmp, "_anuncio_{}.wav".format(i))
        tts.tts_to_file(text=frase, speaker=voz, language="pt", file_path=p, speed=vel)
        MV._cortar_alucinacao(p, frase, log)
        if tr["enfase"] >= LIMIAR_FORTE:
            p2 = os.path.join(tmp, "_anuncio_{}_f.wav".format(i))
            p = _tratar_trecho(p, tr["enfase"], p2, ff)
        y, sr = sf.read(p)
        y = y if y.ndim == 1 else y.mean(1)
        ini = sum(len(x) for x in partes) / sr
        tr["ini"], tr["fim"] = round(ini, 3), round(ini + len(y) / sr, 3)   # onde o trecho ficou (para medir)
        pausa = 0.45 if (i + 1 < len(plano) and plano[i + 1]["final"]) else (0.25 if tr["texto"][-1:] in ".!?" else 0.12)
        partes += [y, np.zeros(int(pausa * sr))]
    if not partes:
        raise RuntimeError("Texto vazio.")
    voz_arr = np.concatenate(partes[:-1])
    sf.write(destino_wav, voz_arr, sr)
    return destino_wav, plano


def _medir_lufs(ff, cam):
    r = subprocess.run([ff, "-hide_banner", "-i", cam, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
    return float(m[-1]) if m else None


def _acertar_volume(ff, src_wav, destino, alvo=-14.0):
    """2a passada: o loudnorm de uma passada errava ate 2 LU (medido 16/11).
    Mede e corrige o ganho exato, com limitador de pico."""
    L = _medir_lufs(ff, src_wav)
    ganho = 0.0 if L is None else max(-20.0, min(20.0, alvo - L))
    cmd = [ff, "-y", "-v", "error", "-i", src_wav, "-af", "volume={:.2f}dB,alimiter=limit=0.89:level=false".format(ganho), "-ar", "44100"]
    cmd += (["-codec:a", "libmp3lame", "-q:a", "2"] if destino.lower().endswith(".mp3") else []) + [destino]
    subprocess.run(cmd, capture_output=True)
    return destino


def mixar(voz_wav, trilha, destino, volume_trilha_db=-16.0, log=print):
    """Trilha de fundo com DUCKING (abaixa quando a voz fala), entrada e saida
    suaves e volume final de radio (-14 LUFS). trilha=None -> so a voz."""
    ff = _ff()
    if not trilha:
        return _acertar_volume(ff, voz_wav, destino)
    import soundfile as sf
    total = sf.info(voz_wav).duration + 2.5   # 1 s de entrada da trilha + 1,5 s de cauda
    fc = ("[1:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{t:.2f},asetpts=PTS-STARTPTS,volume={v}dB,"
          "afade=t=in:d=0.8,afade=t=out:st={fo:.2f}:d=1.8[mus];"
          "[0:a]aresample=44100,aformat=channel_layouts=stereo,adelay=1000|1000,apad=pad_dur=1.5,asplit=2[voz][sc];"
          "[mus][sc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=350:makeup=1[duck];"
          "[duck][voz]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.0:LRA=9[out]"
          ).format(t=total, v=volume_trilha_db, fo=max(0.0, total - 1.8))
    tmp_mix = os.path.join(tempfile.gettempdir(), "_anuncio_mix.wav")
    cmd = [ff, "-y", "-v", "error", "-i", voz_wav, "-stream_loop", "-1", "-i", trilha, "-filter_complex", fc,
           "-map", "[out]", "-t", "{:.2f}".format(total), "-ar", "44100", tmp_mix]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("Mix do anuncio falhou: " + (r.stderr or "")[-300:])
    return _acertar_volume(ff, tmp_mix, destino)
