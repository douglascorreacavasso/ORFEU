# -*- coding: utf-8 -*-
"""
analise_musica.py - o ORFEU entende a CONSTRUCAO de uma musica (30/11/2026, pedido do doug).

estrutura(musica_inteira)  -> a musica INTEIRA:
  - palavras cantadas com o tempo e a NOTA de cada uma;
  - LINHAS da letra (pela pausa do canto) com as notas da melodia;
  - SECOES: Intro, Verso, Pre-refrao, Refrao, Ponte, Instrumental, Final - onde comeca e termina cada uma,
    o que se REPETE e QUANTAS VEZES (pela harmonia do audio + pelas linhas de letra que voltam iguais);
  - INSTRUMENTOS de cada secao (separacao em 6 faixas: voz, bateria, baixo, guitarra, piano, outros).
janela(estrutura, ini, fim) -> o mesmo, so do trecho usado nos exercicios (tempo do trecho).
analisar_versao(audio, idioma, secoes) -> para uma versao recriada (mesmo tempo do trecho): o que foi
  cantado, as notas e os instrumentos de cada secao do original.
Tudo medido do proprio audio. O leitor de palavras e de fora (faster-whisper), so referencia.
"""
import difflib
import os
import re
import unicodedata

import numpy as np

NOMES_FAIXA = {"vocals": "voz", "drums": "bateria", "bass": "baixo", "guitar": "guitarra", "piano": "piano", "other": "outros"}
TAG = {"Intro": "[Intro]", "Verso": "[Verse]", "Pré-refrão": "[Pre-Chorus]", "Refrão": "[Chorus]", "Ponte": "[Bridge]",
       "Instrumental": "[Instrumental]", "Final": "[Outro]"}
_demucs = None


def _separar(cam, dispositivo=None):
    """6 faixas do audio (htdemucs_6s). Devolve (faixas{nome: mono np}, sr)."""
    import torch
    import librosa
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    global _demucs
    if _demucs is None:
        _demucs = get_model("htdemucs_6s").eval()
    y, sr = librosa.load(cam, sr=_demucs.samplerate, mono=False)
    if y.ndim == 1:
        y = np.stack([y, y])
    dev = dispositivo or ("cuda" if torch.cuda.is_available() else "cpu")
    with torch.no_grad():
        out = apply_model(_demucs, torch.tensor(y, dtype=torch.float32)[None], device=dev)[0]
    res = {n: out[i].mean(0).cpu().numpy() for i, n in enumerate(_demucs.sources)}
    del out
    if dev == "cuda":
        torch.cuda.empty_cache()
    return res, _demucs.samplerate


def _norm(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", t).strip()


def parecida(a, b):
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _palavras(voz, sr, idioma):
    import sys
    import soundfile as sf
    import tempfile
    from portabilidade import path_for
    from pathlib import Path
    external=Path(path_for("ORFEU_AUD_BASE_DIR","integracoes/aud_base",r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE"))
    if external.is_dir() and str(external) not in sys.path:sys.path.insert(0,str(external))
    try:import aud_base as A
    except ImportError as exc:raise RuntimeError("Análise musical avançada: configure ORFEU_AUD_BASE_DIR com aud_base autorizado.") from exc
    fd,tmp=tempfile.mkstemp(prefix="orfeu_voz_analise_",suffix=".wav");os.close(fd)
    try:
        sf.write(tmp, voz, sr)
        segs, info = A.whisper().transcribe(tmp, language=idioma, beam_size=1, vad_filter=True, word_timestamps=True)
        out = []
        for s in segs:
            for w in (s.words or []):
                if w.word.strip():
                    out.append([round(float(w.start), 2), round(float(w.end), 2), w.word.strip()])
        return out, getattr(info, "language", idioma)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _notas(voz, sr, pal):
    """nome da nota de cada palavra (mediana do tom da voz durante a palavra)."""
    import librosa
    if not pal:
        return []
    y = librosa.resample(voz, orig_sr=sr, target_sr=16000)
    hop = 256
    f0 = librosa.yin(y, fmin=70, fmax=1000, sr=16000, frame_length=1024, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0]
    n = min(len(f0), len(rms))
    lim = 0.15 * (rms[:n].max() + 1e-9)
    out = []
    for s, e, _ in pal:
        a = int(s * 16000 / hop)
        b = min(n, max(a + 1, int(e * 16000 / hop)))
        f = f0[a:b][rms[a:b] > lim]
        f = f[(f > 70) & (f < 1000)]
        out.append(librosa.hz_to_note(float(np.median(f)), unicode=False) if len(f) else "-")
    return out


def _f0_mediana(voz, sr):
    import librosa
    y = librosa.resample(voz, orig_sr=sr, target_sr=16000)
    f0 = librosa.yin(y, fmin=70, fmax=1000, sr=16000, frame_length=1024, hop_length=256)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=256)[0]
    n = min(len(f0), len(rms))
    f = f0[:n][rms[:n] > 0.15 * (rms[:n].max() + 1e-9)]
    f = f[(f > 70) & (f < 1000)]
    return round(float(np.median(f)), 1) if len(f) else None


def _linhas(pal, pausa=0.55, max_pal=9):
    linhas, atual = [], []
    for p in pal:
        # frase nova: pausa no canto, linha comprida, ou palavra com maiuscula (o leitor marca o comeco de frase)
        maiuscula = p[2][:1].isupper() and _norm(p[2]) not in ("i", "im", "ive", "ill", "id") and len(atual) >= 3
        if atual and (p[0] - atual[-1][1] >= pausa or len(atual) >= max_pal or maiuscula):
            linhas.append(atual)
            atual = []
        atual.append(p)
        if re.search(r"[.!?]$", p[2]) and len(atual) >= 3:
            linhas.append(atual)
            atual = []
    if atual:
        linhas.append(atual)
    return linhas


def _instrumentos(faixas, sr, ini, fim):
    a, b = int(ini * sr), int(fim * sr)
    if b <= a:
        return [], {}
    en = {NOMES_FAIXA[k]: float(np.sqrt(np.mean(v[a:b] ** 2))) for k, v in faixas.items()}
    tot = sum(en.values()) or 1e-9
    parte = {k: round(v / tot, 3) for k, v in en.items()}
    return [k for k, v in sorted(parte.items(), key=lambda kv: -kv[1]) if v >= 0.10], parte


def _fronteiras(mix, sr, dur):
    """fronteiras das partes pela harmonia e pelo timbre (~1 s por coluna)."""
    import librosa
    y = librosa.resample(mix, orig_sr=sr, target_sr=22050)
    hop = 512
    croma = librosa.feature.chroma_cqt(y=y, sr=22050, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=22050, hop_length=hop, n_mfcc=13)
    n = min(croma.shape[1], mfcc.shape[1])
    passo = int(round(22050 / hop))                     # ~1 s
    idx = librosa.util.fix_frames(np.arange(0, n, passo), x_max=n)
    cr = librosa.util.sync(croma[:, :n], idx, aggregate=np.median)
    mf = librosa.util.sync(mfcc[:, :n], idx, aggregate=np.mean)
    mf = (mf - mf.mean(1, keepdims=True)) / (mf.std(1, keepdims=True) + 1e-9)
    feat = np.vstack([cr * 3, mf * 0.5])
    seg_s = idx[:-1] * hop / 22050.0                    # segundo de cada coluna
    k = int(max(2, min(16, round(dur / 11))))
    if feat.shape[1] <= k + 1:
        return [(0.0, dur)], cr, seg_s
    lim = librosa.segment.agglomerative(feat, k)
    tempos = sorted(set([0.0] + [float(seg_s[min(b, len(seg_s) - 1)]) for b in lim if b > 0] + [dur]))
    partes = []
    for a, b in zip(tempos[:-1], tempos[1:]):
        if partes and b - a < 4.0:                      # parte curta demais junta com a anterior
            partes[-1] = (partes[-1][0], b)
        else:
            partes.append((a, b))
    if len(partes) > 1 and partes[0][1] - partes[0][0] < 4.0:
        partes[1] = (partes[0][0], partes[1][1])
        partes = partes[1:]
    return partes, cr, seg_s


def _rotular(partes, cr, seg_s, linhas):
    """A, B, C... : partes com a mesma harmonia OU com as mesmas linhas de letra recebem a mesma letra."""
    centro = cr.mean(1, keepdims=True)
    medias = []
    for a, b in partes:
        cols = np.where((seg_s >= a) & (seg_s < b))[0]
        m = (cr[:, cols].mean(1) if len(cols) else cr.mean(1)) - centro[:, 0]
        medias.append(m / (np.linalg.norm(m) + 1e-9))
    texto = [[l["texto"] for l in linhas if a <= l["ini"] < b] for a, b in partes]
    rot = []
    for i in range(len(partes)):
        achou = None
        for j in range(i):
            mesma_letra = False
            if texto[i] and texto[j]:
                iguais = sum(1 for t in texto[i] if any(parecida(t, o) >= 0.75 for o in texto[j]))
                mesma_letra = iguais >= max(1, 0.5 * len(texto[i]))
            dur_ok = 0.5 <= (partes[i][1] - partes[i][0]) / max(1e-9, partes[j][1] - partes[j][0]) <= 2.0
            if mesma_letra or (dur_ok and float(medias[i] @ medias[j]) >= 0.80):
                achou = rot[j]
                break
        rot.append(achou if achou is not None else chr(65 + len(set(rot))))
    return rot


def estrutura(cam, idioma=None, dispositivo=None, guardar_voz=None):
    """analisa a MUSICA INTEIRA. guardar_voz=(caminho, ini, fim): grava a voz separada desse trecho (referencia da cantora)."""
    faixas, sr = _separar(cam, dispositivo)
    dur = len(faixas["vocals"]) / sr
    if guardar_voz:
        import soundfile as sf
        caminho, ini, fim = guardar_voz
        sf.write(caminho, faixas["vocals"][int(ini * sr):int(fim * sr)], sr)
    pal, idi = _palavras(faixas["vocals"], sr, idioma)
    for p, nt in zip(pal, _notas(faixas["vocals"], sr, pal)):
        p.append(nt)
    linhas = []
    for ln in _linhas(pal):
        linhas.append({"ini": ln[0][0], "fim": ln[-1][1], "texto": " ".join(p[2] for p in ln),
                       "notas": " ".join(p[3] for p in ln)})
    for i, l in enumerate(linhas):
        l["repete"] = sum(1 for j, o in enumerate(linhas) if j != i and parecida(l["texto"], o["texto"]) >= 0.75)
    partes, cr, seg_s = _fronteiras(sum(faixas.values()), sr, dur)
    rot = _rotular(partes, cr, seg_s, linhas)
    secs = []
    for (a, b), r in zip(partes, rot):
        inst, parte = _instrumentos(faixas, sr, a, b)
        ls = [l for l in linhas if a <= l["ini"] < b]
        secs.append({"ini": round(a, 2), "fim": round(b, 2), "rotulo": r, "instrumentos": inst, "energia": parte,
                     "cantada": bool(ls) and parte.get("voz", 0) >= 0.06,
                     "linhas_que_repetem": sum(1 for l in ls if l["repete"]), "n_linhas": len(ls)})
    _nomear(secs, dur)
    for l in linhas:
        l["secao"] = next((i for i, s in enumerate(secs) if s["ini"] <= l["ini"] < s["fim"]), len(secs) - 1)
    voz_f0 = _f0_mediana(faixas["vocals"], sr)
    return {"idioma": idi, "duracao": round(dur, 2), "f0_voz_hz": voz_f0,
            "palavras": pal, "linhas": linhas, "secoes": secs,
            "resumo": resumo(secs)}


def _nomear(secs, dur):
    cont = {}
    for s in secs:
        cont[s["rotulo"]] = cont.get(s["rotulo"], 0) + 1
    # refrao: o grupo cantado que mais volta e cujas linhas de letra mais se repetem
    pont = {}
    for s in secs:
        if s["cantada"]:
            pont[s["rotulo"]] = pont.get(s["rotulo"], 0) + s["linhas_que_repetem"] + (1.5 if cont[s["rotulo"]] >= 2 else 0)
    refrao = max(pont, key=pont.get) if pont and max(pont.values()) >= 2 else None
    visto_refrao = False
    for i, s in enumerate(secs):
        if not s["cantada"]:
            s["nome"] = "Intro" if i == 0 else ("Final" if i == len(secs) - 1 else "Instrumental")
        elif s["rotulo"] == refrao:
            s["nome"] = "Refrão"
            visto_refrao = True
        elif visto_refrao and cont[s["rotulo"]] == 1 and s["ini"] >= 0.55 * dur:
            s["nome"] = "Ponte"
        else:
            s["nome"] = "Verso"
    for i, s in enumerate(secs[:-1]):
        if s["nome"] == "Verso" and secs[i + 1]["nome"] == "Refrão" and (s["fim"] - s["ini"]) <= 16 \
                and i > 0 and secs[i - 1]["nome"] in ("Verso", "Intro", "Instrumental", "Refrão"):
            if i > 0 and secs[i - 1]["nome"] == "Verso" or s["rotulo"] != secs[i - 1]["rotulo"]:
                s["nome"] = "Pré-refrão"
    vez = {}
    tot = {}
    for s in secs:
        tot[s["nome"]] = tot.get(s["nome"], 0) + 1
    for s in secs:
        vez[s["nome"]] = vez.get(s["nome"], 0) + 1
        s["vez"], s["vezes"] = vez[s["nome"]], tot[s["nome"]]


def resumo(secs):
    """ex.: Intro → Verso 1 → Pré-refrão 1 → Refrão 1 → ... (refrão 3 vezes)"""
    passos = [f'{s["nome"]} {s["vez"]}' if s["vezes"] > 1 else s["nome"] for s in secs]
    tot = {}
    for s in secs:
        tot[s["nome"]] = s["vezes"]
    vezes = ", ".join(f"{k.lower()} {v} vez{'es' if v > 1 else ''}" for k, v in tot.items() if k in ("Verso", "Refrão", "Pré-refrão", "Ponte"))
    return " → ".join(passos) + (f"  ({vezes})" if vezes else "")


def janela(est, ini, fim):
    """so o trecho [ini, fim] da musica inteira, com o tempo do trecho (0 = comeco do trecho)."""
    def dentro(t):
        return ini - 0.05 <= t < fim
    pal = [[round(p[0] - ini, 2), round(p[1] - ini, 2), p[2], p[3] if len(p) > 3 else "-"] for p in est["palavras"] if dentro(p[0])]
    secs = []
    mapa = {}
    for i, s in enumerate(est["secoes"]):
        a, b = max(s["ini"], ini), min(s["fim"], fim)
        if b - a >= 1.0:
            mapa[i] = len(secs)
            d = dict(s)
            d["ini"], d["fim"] = round(a - ini, 2), round(b - ini, 2)
            d["na_musica"] = [s["ini"], s["fim"]]
            secs.append(d)
    linhas = []
    for l in est["linhas"]:
        if dentro(l["ini"]):
            d = dict(l)
            d["ini"], d["fim"] = round(l["ini"] - ini, 2), round(l["fim"] - ini, 2)
            d["secao"] = mapa.get(l["secao"], max(0, len(secs) - 1))
            d["palavras"] = [p for p in pal if d["ini"] - 0.01 <= p[0] <= d["fim"] + 0.01]
            linhas.append(d)
    return {"idioma": est["idioma"], "duracao": round(fim - ini, 2), "palavras": pal, "linhas": linhas, "secoes": secs,
            "resumo_musica": est.get("resumo", ""), "f0_voz_hz": est.get("f0_voz_hz")}


def analisar_versao(cam, idioma, secoes, dispositivo=None, professor=None):
    """versao recriada (mesmo tempo do trecho): palavras cantadas + notas + linhas, e os instrumentos em cada secao do original."""
    faixas, sr = _separar(cam, dispositivo)
    pal, idi = _palavras(faixas["vocals"], sr, idioma)
    for p, nt in zip(pal, _notas(faixas["vocals"], sr, pal)):
        p.append(nt)
    secs = []
    for s in secoes:
        inst, parte = _instrumentos(faixas, sr, s["ini"], s["fim"])
        secs.append({"ini": s["ini"], "fim": s["fim"], "nome": s.get("nome"), "vez": s.get("vez"), "vezes": s.get("vezes"),
                     "instrumentos": inst, "energia": parte})
    linhas = []
    for ln in _linhas(pal):
        sec = next((i for i, s in enumerate(secs) if s["ini"] <= ln[0][0] < s["fim"]), max(0, len(secs) - 1))
        linhas.append({"ini": ln[0][0], "fim": ln[-1][1], "texto": " ".join(p[2] for p in ln),
                       "notas": " ".join(p[3] for p in ln), "secao": sec, "palavras": ln})
    res = {"idioma": idi, "palavras": pal, "linhas": linhas, "secoes": secs, "f0_voz_hz": _f0_mediana(faixas["vocals"], sr)}
    if professor and professor.get("voz") is not None and pal:
        # 06/12: o karaoke da voz humana original é o professor: pronúncia palavra por palavra e fala robótica
        try:
            import librosa
            import professor_karaoke as PK
            v16 = librosa.resample(faixas["vocals"], orig_sr=sr, target_sr=PK.SR).astype(np.float32)
            pron, lim = PK.pronuncia(professor["voz"], professor.get("palavras") or [], v16, [p[:3] for p in pal])
            erradas = {(round(x[0], 2), x[2]) for x in pron if x[4]}
            for l in linhas:
                for p in l["palavras"]:
                    if (round(p[0], 2), p[2]) in erradas:
                        if len(p) < 4:
                            p.append("-")
                        p.append("errada")
            var_v = PK.variacao(v16)
            res["professor"] = {"comparadas": len(pron), "erradas": [x[2] for x in pron if x[4]], "limite": lim,
                                "variacao": var_v, "naturalidade": PK.naturalidade(var_v, professor.get("variacao") or {})}
        except Exception as e:
            res["professor_erro"] = repr(e)[:160]
    return res


def letra_com_tags(analise, linhas_texto=None):
    """letra organizada por secao, com as tags que o motor entende ([Verse], [Chorus]...)."""
    out, ult = [], None
    textos = linhas_texto or [l["texto"] for l in analise["linhas"]]
    for l, t in zip(analise["linhas"], textos):
        s = analise["secoes"][l["secao"]] if analise["secoes"] else {"nome": "Verso"}
        if l["secao"] != ult:
            out.append(TAG.get(s["nome"], "[Verse]"))
            ult = l["secao"]
        out.append(t)
    return "\n".join(out)
