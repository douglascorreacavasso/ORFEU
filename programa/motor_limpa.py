# -*- coding: utf-8 -*-
"""
motor_limpa.py - MOTOR LIMPA (ORFEU v8): restauracao e limpeza de audio.

Estava no roadmap como "a construir". Agora existe de verdade, em dois niveis:

  NIVEL 1 (sempre disponivel, sem baixar nada): cadeias de FFmpeg reais para
  denoise (afftdn), de-hum (remocao de zumbido 50/60 Hz), de-click, dereverb
  aproximado, remocao de vento (highpass) e "voz de podcast" limpa. Funciona
  100% offline com o que o ORFEU ja tem.

  NIVEL 2 (plugavel, se instalado): se o DeepFilterNet estiver presente, ele e
  usado para denoise neural de qualidade superior. Se nao estiver, cai no
  nivel 1 - sem quebrar, sem mentir que tem algo que nao tem.

HONESTO: FFmpeg faz denoise/de-click/de-hum de verdade e bem. "dereverb" por
FFmpeg e aproximado (atenua cauda, nao remove reverb perfeitamente - isso
exige modelo neural dedicado). Isso esta dito no dicionario abaixo.
"""

import os
import subprocess

import motor_voz as MV

# Cadeias FFmpeg reais. Chave -> (rotulo, filtro, honestidade).
LIMPEZAS = {
    "denoise": (
        "Remover ruido de fundo",
        "afftdn=nf=-25:nr=12,highpass=f=50",
        "Denoise espectral real (afftdn). Bom para chiado/ar-condicionado.",
    ),
    "denoise_forte": (
        "Remover ruido (forte)",
        "afftdn=nf=-30:nr=20,highpass=f=60,lowpass=f=15000",
        "Denoise agressivo - pode deixar a voz um pouco 'fechada'.",
    ),
    "de_hum": (
        "Remover zumbido eletrico (50/60 Hz)",
        "highpass=f=45,equalizer=f=50:t=q:w=8:g=-30,equalizer=f=60:t=q:w=8:g=-30,"
        "equalizer=f=120:t=q:w=8:g=-20",
        "Corta o hum da rede eletrica (50 e 60 Hz + harmonico).",
    ),
    "de_click": (
        "Remover cliques e estalos",
        "adeclick,adeclip",
        "Remove cliques/estalos (adeclick) e clipping leve (adeclip). Real.",
    ),
    "de_vento": (
        "Remover vento / plosivas",
        "highpass=f=120,afftdn=nf=-20",
        "Corta o rumble de vento e sopro no microfone.",
    ),
    "dereverb": (
        "Reduzir eco / ambiente (aproximado)",
        "afftdn=nf=-20,highpass=f=90,acompressor=threshold=-24dB:ratio=2:attack=8:release=180",
        "APROXIMADO: atenua cauda de reverb. Remocao perfeita exige modelo neural.",
    ),
    "voz_limpa": (
        "Voz limpa para podcast",
        "highpass=f=80,afftdn=nf=-22:nr=10,adeclick,"
        "acompressor=threshold=-20dB:ratio=3:attack=5:release=100,"
        "equalizer=f=200:t=q:w=1:g=-2,equalizer=f=4500:t=q:w=2:g=2,"
        "loudnorm=I=-16:TP=-1.5",
        "Cadeia completa: denoise + de-click + EQ de voz + loudness padrao podcast.",
    ),
    "telefone_off": (
        "Tirar efeito de telefone (alargar banda)",
        "equalizer=f=300:t=q:w=1:g=3,equalizer=f=3000:t=h:g=4,treble=g=3,bass=g=2",
        "Tenta devolver graves/agudos a um audio 'abafado' de telefone. Limitado.",
    ),
}


def deepfilternet_ok():
    try:
        import df  # noqa  (DeepFilterNet expoe o pacote 'df')
        return True
    except Exception:
        return False


def opcoes():
    """Lista para a UI: id, rotulo, descricao honesta, e qual motor sera usado."""
    tem_dfn = deepfilternet_ok()
    out = []
    for cid, (rotulo, _f, honesto) in LIMPEZAS.items():
        motor = "FFmpeg (nativo)"
        if cid in ("denoise", "denoise_forte") and tem_dfn:
            motor = "DeepFilterNet (neural)"
        out.append({"id": cid, "rotulo": rotulo, "desc": honesto, "motor": motor})
    return out


def limpar(src, destino, tipo, ctx=None, log=print):
    """
    Aplica uma limpeza. Se ctx (da fila) for passado, reporta progresso.
    Usa DeepFilterNet no denoise se disponivel; senao, FFmpeg.
    """
    if ctx:
        ctx.progresso(5, "Preparando...")
        ctx.checar_cancelamento()

    if tipo not in LIMPEZAS:
        raise RuntimeError("Tipo de limpeza desconhecido: {}".format(tipo))

    # Nivel 2: denoise neural se pedido e disponivel
    if tipo in ("denoise", "denoise_forte") and deepfilternet_ok():
        try:
            if ctx:
                ctx.progresso(20, "DeepFilterNet (neural)...")
            return _denoise_dfn(src, destino, log=log)
        except Exception as e:
            log("DeepFilterNet falhou, caindo para FFmpeg: {}".format(e))

    # Nivel 1: FFmpeg
    _rotulo, filtro, _h = LIMPEZAS[tipo]
    if ctx:
        ctx.progresso(30, "Aplicando {}...".format(_rotulo))
        ctx.checar_cancelamento()
    ff = MV._ffmpeg()
    cmd = [ff, "-y", "-i", src, "-af", filtro, "-codec:a", "libmp3lame", "-q:a", "1", destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("FFmpeg: " + (r.stderr[-250:] if r.stderr else "erro"))
    if ctx:
        ctx.progresso(100, "Concluido")
    return destino


def _denoise_dfn(src, destino, log=print):
    """Denoise via DeepFilterNet, convertendo entrada/saida com ffmpeg."""
    import tempfile
    from df.enhance import enhance, init_df, load_audio, save_audio

    ff = MV._ffmpeg()
    wav_in = os.path.join(tempfile.gettempdir(), "_dfn_in.wav")
    wav_out = os.path.join(tempfile.gettempdir(), "_dfn_out.wav")
    subprocess.run([ff, "-y", "-i", src, "-ac", "1", "-ar", "48000", wav_in],
                   capture_output=True)
    model, df_state, _ = init_df()
    audio, _ = load_audio(wav_in, sr=df_state.sr())
    limpo = enhance(model, df_state, audio)
    save_audio(wav_out, limpo, df_state.sr())
    subprocess.run([ff, "-y", "-i", wav_out, "-codec:a", "libmp3lame", "-q:a", "1", destino],
                   capture_output=True)
    return destino
