# -*- coding: utf-8 -*-
"""
motor_afina.py - MOTOR AFINA (ORFEU v8): afinacao e harmonia.

Estava no roadmap como "a construir". Entregue em dois recursos reais:

  1) HARMONIA: gera vozes de harmonia (tercas, quintas, oitava) a partir de um
     vocal, com pitch-shift real do rubberband (o mesmo filtro que o ORFEU ja
     usa em voz_morph), preservando formantes. Mistura tudo num arquivo so.
     Isso funciona 100% offline, agora.

  2) AFINACAO (auto-tune): detecta o tom/escala do trecho (via analise.py, que
     ja existe) e aplica uma correcao SUAVE de pitch para o centro da escala.

HONESTO - o limite do auto-tune local:
  Auto-tune "de verdade" (estilo T-Pain, corrigindo nota a nota em tempo real)
  precisa detectar o pitch instantaneo (f0) quadro a quadro e reescrever cada
  nota para a mais proxima da escala. Isso e o motor "afinacao_pro" abaixo, que
  usa librosa.pyin para f0 e corrige por segmento. Funciona, mas nao e um
  plugin de estudio profissional - e uma correcao honesta baseada em analise
  real. Onde a deteccao de f0 falha (audio polifonico/ruidoso), ele avisa em
  vez de estragar o audio.

Depende de: motor_voz (rubberband via ffmpeg), analise (tom), librosa (f0).
"""

import os
import subprocess
import tempfile

import motor_voz as MV

_NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# intervalos de harmonia em semitons a partir da voz base
HARMONIAS = {
    "terca_acima": ("Terca acima (+4)", [4]),
    "terca_quinta": ("Terca + Quinta (+4,+7)", [4, 7]),
    "oitava_acima": ("Oitava acima (+12)", [12]),
    "oitava_abaixo": ("Oitava abaixo (-12)", [-12]),
    "coral_3vozes": ("Coral 3 vozes (+4,+7,+12)", [4, 7, 12]),
    "grave_dobra": ("Reforco grave (-5,-12)", [-5, -12]),
}


def opcoes_harmonia():
    return [{"id": k, "rotulo": v[0], "intervalos": v[1]} for k, v in HARMONIAS.items()]


def _pitch_shift(src, destino, semitons, log=print):
    """Desloca o pitch em N semitons preservando formante (rubberband)."""
    ff = MV._ffmpeg()
    fator = 2 ** (semitons / 12.0)
    filtro = "rubberband=pitch={:.6f}:pitchq=quality".format(fator)
    cmd = [ff, "-y", "-i", src, "-af", filtro, destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        # fallback: asetrate (altera pitch E duracao) se rubberband faltar
        log("rubberband indisponivel, usando fallback assetrate")
        sr = 44100
        novo = int(sr * fator)
        filtro = "asetrate={},aresample={}".format(novo, sr)
        subprocess.run([ff, "-y", "-i", src, "-af", filtro, destino], capture_output=True)
    return destino


def harmonizar(src, destino, tipo="terca_quinta", volume_harmonia=0.6, ctx=None, log=print):
    """Gera vozes de harmonia e mistura com a original. Retorna o caminho final."""
    if tipo not in HARMONIAS:
        raise RuntimeError("Harmonia desconhecida: {}".format(tipo))
    _rotulo, intervalos = HARMONIAS[tipo]
    ff = MV._ffmpeg()
    tmp = tempfile.gettempdir()

    if ctx:
        ctx.progresso(10, "Normalizando voz base...")
    base = MV.normalizar(src, os.path.join(tmp, "_afina_base.wav"), log=log)

    camadas = [base]
    for i, semi in enumerate(intervalos):
        if ctx:
            ctx.checar_cancelamento()
            ctx.progresso(20 + i * 25, "Gerando harmonia {:+d}...".format(semi))
        h = os.path.join(tmp, "_afina_h{}.wav".format(i))
        _pitch_shift(base, h, semi, log=log)
        camadas.append(h)

    # mixa: base em volume cheio, harmonias em volume_harmonia
    if ctx:
        ctx.progresso(85, "Misturando vozes...")
    inputs = []
    for c in camadas:
        inputs += ["-i", c]
    filtros = []
    for idx in range(len(camadas)):
        vol = 1.0 if idx == 0 else volume_harmonia
        filtros.append("[{}]volume={:.2f}[a{}]".format(idx, vol, idx))
    mix_in = "".join("[a{}]".format(i) for i in range(len(camadas)))
    filtro_complexo = ";".join(filtros) + ";{}amix=inputs={}:normalize=0[out]".format(
        mix_in, len(camadas))
    cmd = [ff, "-y"] + inputs + ["-filter_complex", filtro_complexo,
                                 "-map", "[out]", "-codec:a", "libmp3lame", "-q:a", "1", destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("Mix de harmonia falhou: " + (r.stderr[-250:] if r.stderr else "?"))
    if ctx:
        ctx.progresso(100, "Concluido")
    return destino


def afinacao_pro(src, destino, forca=0.7, ctx=None, log=print):
    """
    Auto-tune honesto: detecta f0 quadro a quadro (librosa.pyin), acha a nota
    da escala mais proxima e corrige o pitch por segmento com forca 0..1.
    Retorna {"url":...} ou {"erro":...} se o audio nao for adequado (poli/ruido).
    """
    try:
        import numpy as np
        import librosa
    except Exception:
        return {"erro": "Afinacao precisa de librosa+numpy. Rode o INSTALAR.bat."}

    if ctx:
        ctx.progresso(10, "Analisando afinacao...")
    wav = MV.normalizar(src, os.path.join(tempfile.gettempdir(), "_afina_in.wav"), log=log)
    y, sr = librosa.load(wav, sr=22050, mono=True)

    try:
        f0, voiced, _ = librosa.pyin(y, fmin=80, fmax=800, sr=sr)
    except Exception as e:
        return {"erro": "Nao consegui detectar a melodia (audio complexo?): {}".format(e)}

    f0v = f0[~np.isnan(f0)]
    if f0v.size < 10:
        return {"erro": "Poucas notas detectadas - este audio parece polifonico "
                        "ou ruidoso demais para auto-tune. Use em vocal solo limpo."}

    if ctx:
        ctx.progresso(40, "Detectando escala...")
    # nota alvo global = mediana arredondada ao semitom
    midi = librosa.hz_to_midi(f0v)
    escala = _escala_maior_proxima(midi)
    # desvio medio (em semitons) da nota mais proxima da escala
    desvios = []
    for m in midi:
        alvo = _mais_proxima_escala(m, escala)
        desvios.append(alvo - m)
    desvio_medio = float(np.median(desvios))
    correcao_semi = desvio_medio * forca

    if abs(correcao_semi) < 0.03:
        log("Audio ja bem afinado (correcao {:.3f} semitom).".format(correcao_semi))

    if ctx:
        ctx.progresso(70, "Corrigindo pitch nota a nota...")
    # 10/11/2026 (auditoria): antes era UMA correcao para o audio inteiro (a
    # mediana). Uma melodia com notas desafinadas para lados diferentes nao
    # melhorava. Agora: cada trecho de nota estavel e corrigido pelo proprio
    # desvio (deslocamento de pitch que preserva a duracao) e os trechos sao
    # emendados com cruzamento curto.
    try:
        hop = 512
        midi_q = np.full(len(f0), np.nan)
        ok = ~np.isnan(f0)
        midi_q[ok] = librosa.hz_to_midi(f0[ok])
        segs, ini = [], 0
        for i in range(1, len(midi_q) + 1):
            fim_seg = (i == len(midi_q)) or (np.isnan(midi_q[i]) != np.isnan(midi_q[i - 1])) or \
                (not np.isnan(midi_q[i]) and not np.isnan(midi_q[i - 1]) and abs(midi_q[i] - midi_q[i - 1]) > 0.5)
            if fim_seg:
                segs.append((ini, i))
                ini = i
        partes = []
        for a, b in segs:
            ya = y[a * hop:min(len(y), b * hop)]
            if ya.size == 0:
                continue
            notas = midi_q[a:b]
            notas = notas[~np.isnan(notas)]
            if notas.size >= 3 and (b - a) * hop / sr >= 0.08:
                m = float(np.median(notas))
                corr = (_mais_proxima_escala(m, escala) - m) * forca
                if abs(corr) > 0.02:
                    ya = librosa.effects.pitch_shift(ya, sr=sr, n_steps=corr)
            partes.append(ya.astype(np.float32))
        if partes:
            xf = int(0.008 * sr)
            out = partes[0]
            for p in partes[1:]:
                if len(out) > xf and len(p) > xf:
                    r = np.linspace(0, 1, xf, dtype=np.float32)
                    out = np.concatenate([out[:-xf], out[-xf:] * (1 - r) + p[:xf] * r, p[xf:]])
                else:
                    out = np.concatenate([out, p])
            import soundfile as sf
            tmpw = os.path.join(tempfile.gettempdir(), "_afina_out.wav")
            sf.write(tmpw, out, sr)
            ff = MV._ffmpeg()
            subprocess.run([ff, "-y", "-i", tmpw] + (["-codec:a", "libmp3lame", "-q:a", "2"] if destino.lower().endswith(".mp3") else []) + [destino],
                           capture_output=True)
        else:
            _pitch_shift(wav, destino, correcao_semi, log=log)
    except Exception as e:
        log("afinacao por nota falhou ({}), usando correcao global".format(e))
        _pitch_shift(wav, destino, correcao_semi, log=log)
    if ctx:
        ctx.progresso(100, "Concluido")
    return {"url_local": destino,
            "correcao_semitons": round(correcao_semi, 3),
            "escala_detectada": escala["nome"]}


def _escala_maior_proxima(midi_vals):
    """Estima a tonica pela classe de nota mais frequente; monta escala maior."""
    import numpy as np
    classes = np.round(midi_vals).astype(int) % 12
    tonica = int(np.bincount(classes, minlength=12).argmax())
    graus = [0, 2, 4, 5, 7, 9, 11]  # maior
    notas = [(tonica + g) % 12 for g in graus]
    return {"tonica": tonica, "nome": _NOTAS[tonica] + " Maior", "notas": set(notas)}


def _mais_proxima_escala(midi, escala):
    """Dado um valor MIDI continuo, retorna o MIDI da nota da escala mais proxima."""
    base = round(midi)
    melhor = base
    melhor_d = 99
    for off in range(-2, 3):
        cand = base + off
        if (cand % 12) in escala["notas"]:
            d = abs(cand - midi)
            if d < melhor_d:
                melhor_d = d
                melhor = cand
    return melhor
