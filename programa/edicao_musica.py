# -*- coding: utf-8 -*-
"""
edicao_musica.py - o menu "Edit" do Suno, feito no Orfeu (17/11/2026), tudo local e sem gastar credito.

Mapeado na conta do Douglas (suno.com, menu "..." de cada musica):
  Edit:  Extend, Crop, Remove section, Reverse, Adjust speed, Fade in, Fade out, Replace section, Get stems,
         Remaster, Open in Studio/Editor.
  Remix: Cover, Reuse prompt, Mashup, Sample this song, Use as inspiration, Voice.
No plano gratis do Suno, Fade in/out, Replace section, Stems e Remaster sao pagos ("Pro"). Aqui sao livres.

Operacoes (todas com ffmpeg, sem modelo):
  cortar(ini, fim)            -> Crop
  remover_trecho(ini, fim)    -> Remove section (emenda com cruzamento suave)
  inverter()                  -> Reverse
  velocidade(fator, manter_tom=True) -> Adjust speed
  fade_in(seg) / fade_out(seg)
  final_suave(seg)            -> conserta FINAL CORTADO SECO: desce o volume nos ultimos segundos e deixa uma cauda
                                 de reverberacao (pedido do Douglas para as musicas do Suno)
  amostra(ini, fim, repeticoes) -> Sample this song (loop de um trecho)
  mashup(outro, ini_outro, mistura) -> Mashup (duas musicas, a segunda entra por cima com cruzamento)
Extend, Replace section, Cover e Reuse prompt ja existem no Orfeu pelo motor de musica (/api/musica_trecho,
/api/musica_cover, /api/musica).
"""
import os
import subprocess


def _ff():
    import motor_voz as MV
    return MV._ffmpeg()


def _dur(cam):
    import soundfile as sf
    try:
        return float(sf.info(cam).duration)
    except Exception:
        import librosa
        return float(librosa.get_duration(path=cam))


def _sr(cam):
    import soundfile as sf
    try:
        return int(sf.info(cam).samplerate)
    except Exception:
        import librosa
        return int(librosa.get_samplerate(cam))


def _rodar(args):
    r = subprocess.run([_ff(), "-y", "-v", "error"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + (r.stderr or "")[-300:])


def _atempo(fator):
    """atempo aceita 0,5 a 2 por passo: divide em passos."""
    partes, f = [], float(fator)
    while f > 2.0:
        partes.append("atempo=2.0")
        f /= 2.0
    while f < 0.5:
        partes.append("atempo=0.5")
        f /= 0.5
    partes.append("atempo={:.5f}".format(f))
    return ",".join(partes)


def aplicar(op, src, destino, p):
    p = p or {}
    dur = _dur(src)
    num = lambda k, d: float(p.get(k, d)) if str(p.get(k, "")).strip() not in ("", "None") else float(d)
    if op == "cortar":
        ini, fim = max(0.0, num("ini", 0)), min(dur, num("fim", dur))
        if fim - ini < 0.5:
            raise ValueError("trecho curto demais")
        _rodar(["-ss", str(ini), "-to", str(fim), "-i", src, destino])
    elif op == "remover_trecho":
        ini, fim = max(0.0, num("ini", 0)), min(dur, num("fim", 0))
        if fim <= ini:
            raise ValueError("fim tem de ser depois do inicio")
        xf = min(0.25, ini, max(0.05, dur - fim))
        _rodar(["-i", src, "-filter_complex",
                f"[0:a]atrim=0:{ini},asetpts=PTS-STARTPTS[a];[0:a]atrim={fim},asetpts=PTS-STARTPTS[b];[a][b]acrossfade=d={xf}:c1=tri:c2=tri[o]",
                "-map", "[o]", destino])
    elif op == "inverter":
        _rodar(["-i", src, "-af", "areverse", destino])
    elif op == "velocidade":
        f = max(0.25, min(4.0, num("fator", 1.0)))
        if p.get("manter_tom", True) not in (False, "false", "0", 0):
            filtro = _atempo(f)
        else:
            sr = _sr(src)
            filtro = f"asetrate={sr}*{f:.5f},aresample={sr}"   # 17/11: usar a taxa real (o motor grava 48 kHz)
        _rodar(["-i", src, "-af", filtro, destino])
    elif op == "fade_in":
        s = max(0.1, min(dur / 2, num("seg", 3)))
        _rodar(["-i", src, "-af", f"afade=t=in:st=0:d={s}", destino])
    elif op == "fade_out":
        s = max(0.1, min(dur / 2, num("seg", 4)))
        _rodar(["-i", src, "-af", f"afade=t=out:st={dur - s}:d={s}", destino])
    elif op == "final_suave":
        # final cortado seco: descida de volume + cauda de reverb (eco suave) de alguns segundos
        s = max(1.0, min(dur / 3, num("seg", 4)))
        cauda = max(0.5, min(6.0, num("cauda", 2.5)))
        _rodar(["-i", src, "-af",
                f"apad=pad_dur={cauda},aecho=0.8:0.6:120|260|450:0.35|0.22|0.12,afade=t=out:st={dur - s}:d={s + cauda}", destino])
    elif op == "amostra":
        ini, fim = max(0.0, num("ini", 0)), min(dur, num("fim", min(dur, 8)))
        rep = int(max(1, min(32, num("repeticoes", 4))))
        sr = _sr(src)
        _rodar(["-i", src, "-af", f"atrim={ini}:{fim},asetpts=PTS-STARTPTS,aloop=loop={rep - 1}:size={int((fim - ini) * sr)}", destino])
    elif op == "mashup":
        outro = p.get("outro_cam")
        if not outro or not os.path.exists(outro):
            raise ValueError("escolha a segunda musica")
        entra = max(0.0, num("ini_outro", dur / 2))
        mix = max(0.1, min(1.0, num("mistura", 0.6)))
        _rodar(["-i", src, "-i", outro, "-filter_complex",
                f"[1:a]adelay={int(entra * 1000)}|{int(entra * 1000)},volume={mix}[b];[0:a][b]amix=inputs=2:duration=longest:normalize=0[o]",
                "-map", "[o]", destino])
    else:
        raise ValueError("operacao desconhecida: " + str(op))
    return destino


def final_seco(cam):
    """Diz se o final esta cortado seco (som forte ate o ultimo instante). Devolve (seco, forca_final/forca_media)."""
    import numpy as np
    import librosa
    y, sr = librosa.load(cam, sr=22050, mono=True)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    if len(rms) < 20:
        return False, 0.0
    med = float(np.median(rms[rms > 1e-4])) if (rms > 1e-4).any() else 1e-4
    fim = float(rms[-max(1, int(0.3 * sr / 512)):].mean())
    return fim > 0.35 * med, round(fim / med, 2)
