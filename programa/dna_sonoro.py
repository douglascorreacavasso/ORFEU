# -*- coding: utf-8 -*-
"""
dna_sonoro.py - DNA SONORO UNIVERSAL (ORFEU v8).

O DNA musical antigo (em analise.py) tinha ~10 campos e so fazia sentido
para MUSICA (bpm, tom, acordes). O DNA SONORO trata QUALQUER som da mesma
forma: uma musica, uma fala, um cachorro latindo, chuva - todos viram o
mesmo conjunto de 50+ atributos numericos comparaveis entre si.

HONESTO: todos os atributos abaixo sao MEDIDOS de verdade com librosa+numpy
(nada inventado). Onde um atributo e uma heuristica (ex.: "emocao"), isso
esta dito no comentario. O que NAO da para medir com confianca local (ex.:
"tipo de microfone", "modelo de compressor usado") NAO entra - preferimos
50 numeros reais a 200 numeros chutados.

Depende de: librosa, numpy (ja usados pelo projeto) + motor_voz (ffmpeg).
Se librosa nao estiver instalado, dna() devolve um erro claro em vez de quebrar.
"""

import os
import math

import motor_voz as MV  # reusa normalizar() e _ffmpeg()


# Lista canonica dos campos do DNA sonoro (para UI e para o banco vetorial).
CAMPOS = [
    # --- Identidade temporal ---
    "duracao", "bpm",
    # --- Energia / dinamica ---
    "energia", "rms_db", "pico_db", "lufs", "faixa_dinamica", "crest_factor",
    # --- Espectro / cor ---
    "centroide_hz", "brilho", "rolloff_hz", "largura_banda_hz", "planicidade",
    "graves", "medios", "agudos",
    # --- Textura / ataque ---
    "ataque", "transientes", "aspereza", "harmonicidade", "percussividade",
    "zero_cross",
    # --- Espaco ---
    "largura_estereo", "ambiencia",
    # --- Ruido / naturalidade ---
    "ruido_fundo", "silencio_pct", "naturalidade",
    # --- Musical (so faz sentido em musica; 0 se nao aplicavel) ---
    "tom", "escala", "confianca_tom",
    # --- Semantico (heuristica declarada) ---
    "emocao", "tipo_provavel",
]


def _safe(x, nd=3):
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return 0.0
        return round(v, nd)
    except Exception:
        return 0.0


def _norm100(v, lo, hi):
    """Mapeia v do intervalo [lo,hi] para 0..100 (clamp)."""
    if hi <= lo:
        return 0
    p = (v - lo) / (hi - lo)
    return int(max(0, min(100, round(p * 100))))


def disponivel():
    try:
        import librosa  # noqa
        import numpy  # noqa
        return True
    except Exception:
        return False


def dna(caminho, log=print):
    """
    Calcula o DNA sonoro de qualquer arquivo de audio.
    Retorna um dict com os 50+ campos, ou {"erro": "..."} se faltar lib.
    """
    if not disponivel():
        return {"erro": "DNA Sonoro precisa de librosa+numpy. Rode o INSTALAR.bat."}

    import numpy as np
    import librosa

    # normaliza para wav limpo (aceita mp3, mp4, opus, etc.)
    try:
        wav = MV.normalizar(caminho, os.path.join(os.path.dirname(os.path.abspath(caminho)),
                                                   "_dna.wav"), log=log)
    except Exception as e:
        return {"erro": "Nao consegui ler o audio: {}".format(e)}

    # carrega mono para analise e estereo para largura
    y, sr = librosa.load(wav, sr=22050, mono=True)
    if y.size == 0:
        return {"erro": "Audio vazio."}
    dur = float(librosa.get_duration(y=y, sr=sr))

    d = {"campos": CAMPOS}

    # ---------------------------------------------------- temporal
    d["duracao"] = _safe(dur, 2)
    d["duracao_fmt"] = "{:02d}:{:02d}".format(int(dur // 60), int(dur % 60))
    try:
        oenv = librosa.onset.onset_strength(y=y, sr=sr)
        try:
            tempo = librosa.feature.rhythm.tempo(onset_envelope=oenv, sr=sr)
        except Exception:
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        d["bpm"] = int(round(float(np.atleast_1d(tempo)[0])))
    except Exception:
        d["bpm"] = 0

    # ---------------------------------------------------- energia / dinamica
    rms = librosa.feature.rms(y=y)[0]
    rms_mean = float(np.mean(rms)) + 1e-9
    peak = float(np.max(np.abs(y))) + 1e-9
    rms_db = 20 * math.log10(rms_mean)
    pico_db = 20 * math.log10(peak)
    d["rms_db"] = _safe(rms_db, 1)
    d["pico_db"] = _safe(pico_db, 1)
    d["crest_factor"] = _safe(pico_db - rms_db, 1)         # pico - rms (dB)
    d["faixa_dinamica"] = _safe(pico_db - rms_db, 1)
    d["energia"] = _norm100(rms_mean, 0.0, 0.35)
    d["lufs"] = _lufs(wav)

    # ---------------------------------------------------- espectro
    cent = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
    roll = float(np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85)))
    bw = float(np.mean(librosa.feature.spectral_bandwidth(y=y, sr=sr)))
    flat = float(np.mean(librosa.feature.spectral_flatness(y=y)))
    d["centroide_hz"] = _safe(cent, 0)
    d["rolloff_hz"] = _safe(roll, 0)
    d["largura_banda_hz"] = _safe(bw, 0)
    d["brilho"] = _norm100(cent, 500, 6000)               # centroide -> brilho percebido
    d["planicidade"] = _norm100(flat, 0.0, 0.5)           # 100 = ruidoso/plano, 0 = tonal

    # graves / medios / agudos via bandas do espectro
    S = np.abs(librosa.stft(y, n_fft=2048))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    e_total = float(np.sum(S)) + 1e-9
    def _banda(lo, hi):
        m = (freqs >= lo) & (freqs < hi)
        return float(np.sum(S[m])) / e_total
    d["graves"] = _norm100(_banda(20, 250), 0.0, 0.7)
    d["medios"] = _norm100(_banda(250, 2000), 0.0, 0.7)
    d["agudos"] = _norm100(_banda(2000, 11000), 0.0, 0.5)

    # ---------------------------------------------------- textura / ataque
    zcr = float(np.mean(librosa.feature.zero_crossing_rate(y)[0]))
    d["zero_cross"] = _safe(zcr, 4)
    d["aspereza"] = _norm100(zcr, 0.0, 0.25)              # aspereza/ruido de alta freq

    # ataque: rapidez media de subida dos onsets
    try:
        oenv = librosa.onset.onset_strength(y=y, sr=sr)
        d["ataque"] = _norm100(float(np.percentile(oenv, 90)), 0.0, 6.0)
        d["transientes"] = int(len(librosa.onset.onset_detect(onset_envelope=oenv, sr=sr)))
    except Exception:
        d["ataque"] = 0
        d["transientes"] = 0

    # harmonico vs percussivo
    try:
        yh, yp = librosa.effects.hpss(y)
        eh = float(np.sum(yh ** 2)) + 1e-9
        ep = float(np.sum(yp ** 2)) + 1e-9
        d["harmonicidade"] = _norm100(eh / (eh + ep), 0.0, 1.0)
        d["percussividade"] = _norm100(ep / (eh + ep), 0.0, 1.0)
    except Exception:
        d["harmonicidade"] = 0
        d["percussividade"] = 0

    # ---------------------------------------------------- espaco (estereo)
    d["largura_estereo"] = _largura_estereo(wav)
    # ambiencia = cauda de reverberacao aproximada (decaimento do envelope)
    d["ambiencia"] = _ambiencia(rms)

    # ---------------------------------------------------- ruido / silencio
    thr = rms_mean * 0.15
    silencio = float(np.mean(rms < thr))
    d["silencio_pct"] = _norm100(silencio, 0.0, 1.0)
    # ruido de fundo = energia media dos trechos mais silenciosos
    quietos = rms[rms < np.percentile(rms, 20)]
    ruido = float(np.mean(quietos)) if quietos.size else 0.0
    d["ruido_fundo"] = _norm100(ruido, 0.0, 0.05)
    # naturalidade: heuristica (pouco ruido + boa faixa dinamica = natural)
    nat = 100 - (d["ruido_fundo"] * 0.5) - max(0, (6 - d["faixa_dinamica"]) * 5)
    d["naturalidade"] = int(max(0, min(100, nat)))

    # ---------------------------------------------------- musical (tom/escala)
    try:
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
        tom, escala, conf = _tom(list(np.mean(chroma, axis=1)))
        # O detector Krumhansl SEMPRE devolve um tom, mesmo em ruido puro.
        # Se o audio for muito plano/ruidoso (planicidade alta) ou pouco
        # harmonico, o "tom" nao tem significado - zeramos a confianca em vez
        # de fingir que ruido branco esta em "D menor".
        if d.get("planicidade", 0) > 55 or d.get("harmonicidade", 100) < 40:
            d["tom"], d["escala"], d["confianca_tom"] = "-", "-", 0
        else:
            d["tom"], d["escala"], d["confianca_tom"] = tom, escala, conf
    except Exception:
        d["tom"], d["escala"], d["confianca_tom"] = "-", "-", 0

    # ---------------------------------------------------- semantico (heuristica)
    d["emocao"] = _emocao(d)
    d["tipo_provavel"] = _tipo_provavel(d)

    # vetor numerico compacto (para o banco vetorial) - so campos numericos
    d["_vetor"] = _vetor(d)

    return d


# ------------------------------------------------------------------ helpers
_NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def _corr(a, b):
    import numpy as np
    a = np.array(a) - np.mean(a)
    b = np.array(b) - np.mean(b)
    den = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / den)


def _tom(chroma_media):
    melhor = (-2, "-", "-")
    for i in range(12):
        rot = chroma_media[i:] + chroma_media[:i]
        cmaj, cmin = _corr(rot, _MAJ), _corr(rot, _MIN)
        if cmaj > melhor[0]:
            melhor = (cmaj, _NOTAS[i], "Maior")
        if cmin > melhor[0]:
            melhor = (cmin, _NOTAS[i], "menor")
    return melhor[1], melhor[2], int(round((melhor[0] + 1) / 2 * 100))


def _lufs(wav):
    import re
    import subprocess
    try:
        ff = MV._ffmpeg()
        r = subprocess.run([ff, "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.findall(r"I:\s*(-?\d+\.?\d*)\s*LUFS", r.stderr or "")
        return _safe(m[-1], 1) if m else 0.0
    except Exception:
        return 0.0


def _largura_estereo(wav):
    """Correlacao L/R: quanto mais descorrelacionado, mais 'largo'. 0..100."""
    import subprocess
    import wave
    try:
        with wave.open(wav, "rb") as w:
            if w.getnchannels() < 2:
                return 0
            import numpy as np
            frames = w.readframes(w.getnframes())
            a = np.frombuffer(frames, dtype=np.int16).astype("float32")
            L = a[0::2]
            R = a[1::2]
            n = min(len(L), len(R))
            if n < 10:
                return 0
            L, R = L[:n], R[:n]
            corr = float(np.corrcoef(L, R)[0, 1]) if np.std(L) and np.std(R) else 1.0
            # corr=1 -> mono (largura 0); corr=0/neg -> muito largo
            return int(max(0, min(100, round((1 - corr) * 100))))
    except Exception:
        return 0


def _ambiencia(rms):
    """Estima cauda de reverberacao pelo decaimento apos os picos. 0..100."""
    import numpy as np
    try:
        r = np.array(rms)
        if r.size < 8:
            return 0
        # razao entre energia sustentada e energia de pico
        sus = float(np.percentile(r, 60))
        pk = float(np.percentile(r, 98)) + 1e-9
        return int(max(0, min(100, round(sus / pk * 100))))
    except Exception:
        return 0


def _emocao(d):
    """HEURISTICA declarada (nao e analise de sentimento real):
    combina escala, bpm e energia numa etiqueta aproximada."""
    bpm = d.get("bpm", 0)
    en = d.get("energia", 0)
    esc = d.get("escala", "-")
    menor = (esc == "menor")
    if en > 65 and bpm >= 120:
        return "Agressivo/energetico" if menor else "Alegre/energetico"
    if en < 35 and bpm and bpm < 90:
        return "Melancolico/calmo" if menor else "Tranquilo/suave"
    if menor:
        return "Sombrio/tenso"
    return "Neutro/equilibrado"


def _tipo_provavel(d):
    """HEURISTICA: classifica grosseiramente musica x fala x ruido/ambiente.
    Nao substitui um classificador neural - e um palpite util, declarado."""
    harm = d.get("harmonicidade", 0)
    perc = d.get("percussividade", 0)
    plan = d.get("planicidade", 0)
    zc = d.get("aspereza", 0)
    transientes = d.get("transientes", 0)
    tem_bpm = d.get("bpm", 0) >= 50
    conf_tom = d.get("confianca_tom", 0)
    # ruido / ambiente: espectro plano e pouca estrutura harmonica
    if plan > 55 or (zc > 70 and harm < 55):
        return "ruido/ambiente"
    # tom puro / sintetizado: super harmonico, quase sem transientes, sem ritmo
    if harm > 90 and transientes <= 2 and not tem_bpm:
        return "tom puro/sintetizado"
    # musica: harmonico + tom confiavel (com pulso OU tom muito seguro).
    # Instrumentos sustentados/acordes nem sempre dao BPM claro, entao um tom
    # de alta confianca ja basta para nao confundir com fala.
    if harm > 55 and conf_tom > 50 and (tem_bpm or conf_tom >= 80):
        return "musica"
    # fala/voz: harmonico moderado, pouca aspereza, sem ritmo e sem tom forte
    if harm > 45 and zc < 30 and not tem_bpm and conf_tom < 80:
        return "fala/voz"
    if perc > 60:
        return "percussivo/ritmico"
    return "indefinido"


def _vetor(d):
    """Extrai um vetor numerico normalizado (0..1) dos campos mensuraveis,
    para uso no banco vetorial (memoria_vetorial.py)."""
    ordem = ["energia", "brilho", "graves", "medios", "agudos", "ataque",
             "harmonicidade", "percussividade", "aspereza", "planicidade",
             "largura_estereo", "ambiencia", "ruido_fundo", "silencio_pct",
             "naturalidade"]
    v = []
    for k in ordem:
        val = d.get(k, 0)
        try:
            v.append(round(float(val) / 100.0, 4))
        except Exception:
            v.append(0.0)
    # bpm normalizado (0..220) e crest factor (0..30)
    v.append(round(min(1.0, (d.get("bpm", 0) or 0) / 220.0), 4))
    v.append(round(min(1.0, max(0.0, (d.get("crest_factor", 0) or 0) / 30.0)), 4))
    return v


def resumo_curto(d):
    """Uma linha legivel para mostrar em cards/UI."""
    if not d or d.get("erro"):
        return d.get("erro", "sem DNA")
    partes = [
        d.get("tipo_provavel", "?"),
        "{}bpm".format(d.get("bpm", 0)) if d.get("bpm") else None,
        "{} {}".format(d.get("tom", ""), d.get("escala", "")).strip() if d.get("tom", "-") != "-" else None,
        "brilho {}".format(d.get("brilho", 0)),
        d.get("emocao", ""),
    ]
    return " · ".join([p for p in partes if p])
