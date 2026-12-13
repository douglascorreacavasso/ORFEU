# -*- coding: utf-8 -*-
"""
motor_video.py - GERADOR DE VIDEO (ORFEU v8).

O que o usuario chamou de "video clip". HONESTO sobre o que e e o que NAO e:

  NAO e geracao de video por IA (isso exigiria um modelo de video de varios GB
  tipo Stable Video Diffusion - fora do escopo local hoje).

  E um COMPOSITOR DE VIDEO via FFmpeg, que monta um MP4 de verdade a partir do
  seu audio, escolhendo um dos estilos visuais:
    - waveform : forma de onda animada sobre um fundo (o classico "lyric video")
    - onda_rgb : forma de onda colorida (showwaves) estilo neon
    - barras   : espectro em barras (showfreqs) reagindo ao som
    - imagem   : uma imagem PARADA que voce envia + a musica (capa de single)
    - imagem_onda : sua imagem de fundo + a onda por cima

  Opcional: um TEXTO/legenda por cima (titulo da musica, @seu_perfil, etc.).

Tudo 100% local, so FFmpeg (que o ORFEU ja usa). Sai um MP4 pronto pra YouTube/
TikTok/Reels. Formato do quadro escolhivel: 16:9 (paisagem) ou 9:16 (vertical).
"""

import os
import subprocess

import motor_voz as MV

# tamanhos de quadro por formato
FORMATOS = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (720, 720),
}

# paletas (cor da onda em hex 0xRRGGBB para o FFmpeg)
CORES = {
    "azul_neon": "0x2FA9FF",
    "ciano": "0x5CE1E6",
    "roxo": "0x9B5CFF",
    "verde": "0x4FD07A",
    "dourado": "0xF0C04A",
    "branco": "0xFFFFFF",
}

ESTILOS = {
    "waveform": "Onda cheia sobre fundo escuro",
    "onda_rgb": "Onda colorida estilo neon (showwaves)",
    "barras": "Barras de espectro reagindo ao som (showfreqs)",
    "imagem": "Sua imagem parada + a musica (capa de single)",
    "imagem_onda": "Sua imagem de fundo + onda por cima",
}


def opcoes():
    return {
        "estilos": [{"id": k, "rotulo": v} for k, v in ESTILOS.items()],
        "formatos": list(FORMATOS.keys()),
        "cores": list(CORES.keys()),
    }


def _dur(path):
    return MV._duracao(path)


def _fonte_texto():
    """Tenta achar uma fonte para o drawtext. Retorna caminho ou None."""
    candidatos = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    for c in candidatos:
        if os.path.exists(c):
            return c
    return None


def _escapar_texto(t):
    # FFmpeg drawtext exige escape de alguns caracteres
    return (t.replace("\\", "\\\\").replace(":", "\\:")
             .replace("'", "\u2019").replace("%", "\\%"))


def gerar(src_audio, destino, estilo="onda_rgb", formato="16:9", cor="azul_neon",
          imagem=None, texto="", ctx=None, log=print):
    """
    Monta um MP4 a partir do audio. Retorna o caminho do destino.
    - src_audio: caminho do audio (qualquer formato; e normalizado)
    - estilo/formato/cor: ver dicionarios acima
    - imagem: caminho de imagem de fundo (usado nos estilos imagem/imagem_onda)
    - texto: legenda opcional por cima
    """
    if ctx:
        ctx.progresso(5, "Preparando audio...")
        ctx.checar_cancelamento()

    ff = MV._ffmpeg()
    w, h = FORMATOS.get(formato, FORMATOS["16:9"])
    cor_hex = CORES.get(cor, CORES["azul_neon"])
    dur = _dur(src_audio) or 30.0

    # audio limpo p/ o video
    wav = MV.normalizar(src_audio, os.path.join(os.path.dirname(os.path.abspath(destino)),
                                                "_video_audio.wav"), log=log)

    if ctx:
        ctx.progresso(25, "Montando cena ({})...".format(estilo))
        ctx.checar_cancelamento()

    fonte = _fonte_texto()
    quer_texto = bool(texto.strip())
    # 10/11/2026 (auditoria): com drawtext, QUALQUER legenda falhava no Windows
    # (o "C:" da fonte quebra o filtro do FFmpeg) e acento/travessao exigiam
    # escapes frageis. A legenda em PNG (PIL) sempre funciona: fica como padrao.
    usa_drawtext = False
    legenda_png = None
    if quer_texto and not usa_drawtext:
        # fallback universal: legenda como imagem PNG sobreposta
        legenda_png = _texto_png(texto, w, h, log=log)
    tem_texto = usa_drawtext  # drawtext inline so quando existe de verdade

    # ---- monta o comando conforme o estilo ----
    if estilo in ("imagem", "imagem_onda") and imagem and os.path.exists(imagem):
        cmd = _cmd_imagem(ff, wav, imagem, destino, w, h, dur, cor_hex,
                          com_onda=(estilo == "imagem_onda"),
                          texto=texto, fonte=fonte, tem_texto=tem_texto,
                          legenda_png=legenda_png)
    elif estilo == "barras":
        cmd = _cmd_barras(ff, wav, destino, w, h, cor_hex, texto, fonte, tem_texto, legenda_png)
    elif estilo == "waveform":
        cmd = _cmd_waveform(ff, wav, destino, w, h, cor_hex, texto, fonte, tem_texto, legenda_png)
    else:  # onda_rgb (default)
        cmd = _cmd_onda_rgb(ff, wav, destino, w, h, cor_hex, texto, fonte, tem_texto, legenda_png)

    if ctx:
        ctx.progresso(45, "Renderizando video (pode levar um pouco)...")
        ctx.checar_cancelamento()

    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("FFmpeg (video): " + (r.stderr[-350:] if r.stderr else "erro"))

    if ctx:
        ctx.progresso(100, "Video pronto")
    return destino


# ------------------------------------------------------------ montadores de cmd
def _tem_drawtext(ff):
    """A build do imageio-ffmpeg costuma vir SEM drawtext (sem libfreetype).
    Detectamos isso uma vez para decidir a estrategia de legenda."""
    global _DRAWTEXT
    if _DRAWTEXT is not None:
        return _DRAWTEXT
    try:
        r = subprocess.run([ff, "-hide_banner", "-filters"],
                           capture_output=True, text=True)
        _DRAWTEXT = "drawtext" in (r.stdout or "")
    except Exception:
        _DRAWTEXT = False
    return _DRAWTEXT


_DRAWTEXT = None


def _texto_png(texto, w, h, log=print):
    """Renderiza a legenda como PNG transparente (RGBA) com PIL. Retorna caminho
    ou None se PIL nao estiver disponivel. Funciona mesmo sem drawtext no FFmpeg."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        log("PIL indisponivel - legenda sera ignorada.")
        return None
    import tempfile
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    tam = max(28, w // 20)
    fonte_path = _fonte_texto()
    try:
        fnt = ImageFont.truetype(fonte_path, tam) if fonte_path else ImageFont.load_default()
    except Exception:
        fnt = ImageFont.load_default()
    # mede o texto (e diminui a fonte ate caber em 90% da largura)
    def _medir(f):
        try:
            bb = dr.textbbox((0, 0), texto, font=f)
            return bb[2] - bb[0], bb[3] - bb[1]
        except Exception:
            return len(texto) * tam // 2, tam
    tw, th = _medir(fnt)
    while tw > w * 0.9 and tam > 14 and fonte_path:
        tam = int(tam * 0.88)
        try:
            fnt = ImageFont.truetype(fonte_path, tam)
        except Exception:
            break
        tw, th = _medir(fnt)
    x = (w - tw) // 2
    y = h - th - 70
    # caixa semi-transparente atras
    pad = 20
    dr.rectangle([x - pad, y - pad, x + tw + pad, y + th + pad], fill=(0, 0, 0, 110))
    # contorno + texto
    for dx in (-2, 2):
        for dy in (-2, 2):
            dr.text((x + dx, y + dy), texto, font=fnt, fill=(0, 0, 0, 200))
    dr.text((x, y), texto, font=fnt, fill=(255, 255, 255, 255))
    out = os.path.join(tempfile.gettempdir(), "_orfeu_legenda.png")
    img.save(out)
    return out


def _drawtext(texto, fonte, w):
    t = _escapar_texto(texto)
    return ("drawtext=fontfile='{}':text='{}':fontcolor=white:fontsize={}:"
            "box=1:boxcolor=black@0.4:boxborderw=18:"
            "x=(w-text_w)/2:y=h-th-60".format(fonte, t, max(28, w // 24)))


def _cmd_onda_rgb(ff, wav, destino, w, h, cor, texto, fonte, tem_texto, legenda_png=None):
    cadeia = ("[0:a]showwaves=s={}x{}:mode=cline:colors={}:rate=25[wv];"
              "color=c=0x0A0F1E:s={}x{}[bg];"
              "[bg][wv]overlay=(W-w)/2:(H-h)/2".format(w, h // 2, cor, w, h))
    return _montar(ff, wav, cadeia, destino, texto, fonte, tem_texto, legenda_png, w)


def _cmd_waveform(ff, wav, destino, w, h, cor, texto, fonte, tem_texto, legenda_png=None):
    cadeia = ("[0:a]showwaves=s={}x{}:mode=p2p:colors={}:draw=full[wv];"
              "color=c=0x0A0F1E:s={}x{}[bg];"
              "[bg][wv]overlay=0:(H-h)/2".format(w, h, cor, w, h))
    return _montar(ff, wav, cadeia, destino, texto, fonte, tem_texto, legenda_png, w)


def _cmd_barras(ff, wav, destino, w, h, cor, texto, fonte, tem_texto, legenda_png=None):
    cadeia = ("[0:a]showfreqs=s={}x{}:mode=bar:ascale=log:colors={}[fq];"
              "color=c=0x0A0F1E:s={}x{}[bg];"
              "[bg][fq]overlay=0:0".format(w, h, cor, w, h))
    return _montar(ff, wav, cadeia, destino, texto, fonte, tem_texto, legenda_png, w)


def _cmd_imagem(ff, wav, imagem, destino, w, h, dur, cor, com_onda, texto, fonte,
                tem_texto, legenda_png=None):
    base = ("[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
            "crop={w}:{h},setsar=1[bg]".format(w=w, h=h))
    if com_onda:
        cadeia = (base + ";[0:a]showwaves=s={}x{}:mode=cline:colors={}:rate=25[wv];"
                  "[bg][wv]overlay=(W-w)/2:H-h-40".format(w, h // 3, cor))
    else:
        cadeia = base + ";[bg]null"
    # a imagem de fundo e o input 1; a legenda (se houver) sera o input 2
    filtros, extra_in = _fechar2(cadeia, texto, fonte, tem_texto, legenda_png, w,
                                 idx_legenda=2)
    cmd = [ff, "-y", "-i", wav, "-loop", "1", "-i", imagem]
    for ii in extra_in:
        cmd += ii
    cmd += ["-filter_complex", filtros, "-map", "[v]", "-map", "0:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-tune", "stillimage",
            "-c:a", "aac", "-b:a", "192k", "-t", str(dur), "-shortest", destino]
    return cmd


def _montar(ff, wav, cadeia, destino, texto, fonte, tem_texto, legenda_png, w):
    """Caso comum: input 0 = audio. Legenda (se PNG) entra como input 1."""
    filtros, extra_in = _fechar2(cadeia, texto, fonte, tem_texto, legenda_png, w,
                                 idx_legenda=1)
    cmd = [ff, "-y", "-i", wav]
    for ii in extra_in:
        cmd += ii
    cmd += ["-filter_complex", filtros, "-map", "[v]", "-map", "0:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", destino]
    return cmd


def _fechar2(cadeia, texto, fonte, tem_texto, legenda_png, w, idx_legenda):
    """
    Fecha a cadeia de filtros no label final [v]. Tres casos:
      - drawtext disponivel (tem_texto=True): aplica drawtext inline.
      - legenda PNG: adiciona a imagem como input e sobrepoe via overlay.
      - sem texto: so fecha com [v].
    Retorna (filtros, lista_de_inputs_extra).
    """
    if tem_texto:
        return "{}[vtmp];[vtmp]{}[v]".format(cadeia, _drawtext(texto, fonte, w)), []
    if legenda_png:
        # a cadeia termina no video sem label; nomeamos [base] e sobrepomos o PNG
        filtros = "{}[base];[base][{}:v]overlay=0:0[v]".format(cadeia, idx_legenda)
        return filtros, [["-i", legenda_png]]
    return "{}[v]".format(cadeia), []
