"""Karaokê: tom e velocidade do acompanhamento e vídeo com a letra pintada no tempo do canto."""
import hashlib
import math
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path

SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FORMATOS = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1), "4:3": (4, 3)}
ALTURAS = (720, 1080, 2160, 4320)
QUADROS = (24, 25, 30, 60)
FONTES = ("Segoe UI Semibold", "Segoe UI", "Arial", "Verdana", "Georgia", "Trebuchet MS", "Impact")


def _num(v, lo, hi, padrao):
    v = padrao if v is None else v
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("Ajuste fora do limite.")
    return v


def _cor(v, padrao):
    v = str(v or padrao)
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        raise ValueError("Cor inválida.")
    return f"&H00{v[5:7]}{v[3:5]}{v[1:3]}".upper()


def _t(s):
    c = max(0, round(s * 100))
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


def tamanho(formato, altura):
    a, b = FORMATOS[formato]
    menor = altura                      # 1080p quer dizer 1080 no lado menor, também no vídeo em pé
    w, h = (round(menor * a / b), menor) if a >= b else (menor, round(menor * b / a))
    return w // 2 * 2, h // 2 * 2


def encolher(t):
    """Frase longa encolhe para caber em duas linhas. A mesma conta está em estudio-exportar.js."""
    return max(.4, min(1, 17 / max(map(len, t.split()), default=1), 34 / max(1, len(t))))


def legenda(linhas, w, h, fonte, ativa, letra, velocidade=1.0):
    """Duas linhas na tela: a que está sendo cantada, pintada aos poucos, e a próxima."""
    ls = []
    for x in linhas:
        a, b, t = _num(x.get("inicio"), 0, 7200, None), _num(x.get("fim"), 0, 7200, None), re.sub(r"[{}\\\r\n]+", " ", str(x.get("texto") or "")).strip()[:300]
        if t and b > a:
            ls.append((a / velocidade, b / velocidade, t))
    if not ls:
        raise ValueError("A letra desta música ainda não tem tempos. Sincronize em Editar versão, Letra no tempo.")
    ls.sort()
    lado = min(w, h)
    corpo = round(w * .086 * 1.33)  # mesma medida da prévia na tela; o ASS conta a altura inteira da letra
    menor = lambda t: round(corpo * encolher(t))
    margem = round(w * .05)
    cab = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           f"Style: K,{fonte},{corpo},{ativa},{letra},&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{max(1, lado / 540):.1f},0,5,{margem},{margem},0,1\n\n"
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = []
    for i, (a, b, t) in enumerate(ls):
        ant = ls[i - 1][1] if i else 0
        prox = ls[i + 1] if i + 1 < len(ls) else None
        entra = max(ant, a - 3)
        sai = min(b + 1.2, prox[0]) if prox else b + 1.2
        # o preenchimento acompanha as palavras, na proporção do tamanho de cada uma
        pal, n, resto = re.findall(r"\S+\s*", t), max(1, len(t)), round((b - a) * 100)
        k, usado = f"{{\\fs{menor(t)}\\k{round((a - entra) * 100)}}}", 0
        for j, p in enumerate(pal):
            c = resto - usado if j == len(pal) - 1 else round(resto * len(p) / n)
            usado += c
            k += f"{{\\kf{max(1, c)}}}{p}"
        depois = f"\\N{{\\fs{menor(prox[2])}\\k30000}}{prox[2]}" if prox and prox[0] - b < 6 else ""
        ev.append(f"Dialogue: 0,{_t(entra)},{_t(max(sai, entra + .1))},K,,0,0,0,,{k}{depois}")
    return cab + "\n".join(ev) + "\n"


class Karaoke:
    def __init__(self, estudio):
        self.e, self.bib = estudio, estudio.bib

    def transpor(self, d):
        """Muda o tom (semitons) e a velocidade sem mexer no original. Fica guardado para não refazer."""
        ff, p = self.e.ffmpeg(), self.e.fonte(d.get("url"))
        tom, vel = int(_num(d.get("tom"), -12, 12, 0)), float(_num(d.get("velocidade"), .5, 2, 1))
        if not tom and vel == 1:
            return {"url": d["url"]}
        st = p.stat()
        q = self.bib.gerados / ("pista_" + hashlib.sha256(f"{p.name}|{st.st_size}|{st.st_mtime_ns}|{tom}|{vel:.3f}".encode()).hexdigest()[:20] + "_tom.wav")
        if not q.is_file():
            tmp = q.with_suffix(".parcial.wav")
            r = subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-i", str(p), "-map", "0:a:0", "-af", f"aresample=48000,rubberband=pitch={2 ** (tom / 12):.6f}:tempo={vel:.4f}", "-ar", "48000", "-c:a", "pcm_s16le", str(tmp)],
                               capture_output=True, text=True, errors="replace", timeout=900, creationflags=SEM_JANELA)
            if r.returncode:
                tmp.unlink(missing_ok=True)
                raise ValueError("Não consegui mudar o tom: " + r.stderr[-160:])
            os.replace(tmp, q)
        return {"url": "/gerados/" + q.name}

    def _codec(self, ff, w, h, fps):
        """Placa de vídeo quando ela aceita este tamanho; senão, o processador."""
        for c in (["h264_nvenc", "hevc_nvenc"] if max(w, h) <= 4096 else ["hevc_nvenc"]):
            r = subprocess.run([ff, "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"color=black:s={w}x{h}:r={fps}:d=0.2", "-c:v", c, "-f", "null", "-"], capture_output=True, timeout=60, creationflags=SEM_JANELA)
            if not r.returncode:
                return ["-c:v", c, "-preset", "p4", "-rc", "vbr", "-cq", "21", "-b:v", "0", *(["-tag:v", "hvc1"] if c[0:4] == "hevc" else [])], True
        return ["-c:v", "libx264", "-preset", "veryfast" if h <= 2160 and w <= 3840 else "ultrafast", "-crf", "20", "-threads", str(max(1, (os.cpu_count() or 4) // 2))], False

    def video(self, d):
        ff, src = self.e.ffmpeg(), self.e.fonte(d.get("url"))
        formato, alt, fps, fundo = d.get("formato"), d.get("altura"), d.get("fps"), d.get("fundo")
        if formato not in FORMATOS or alt not in ALTURAS or fps not in QUADROS or fundo not in ("preto", "verde", "video") or d.get("fonte") not in FONTES:
            raise ValueError("Opção de vídeo inválida.")
        w, h = tamanho(formato, alt)
        dur = float(_num(d.get("duracao"), 1, 7200, None))
        ass = legenda(d.get("linhas") or [], w, h, d["fonte"], _cor(d.get("cor_ativa"), "#00f5b0"), _cor(d.get("cor_letra"), "#ffffff"))
        fv = self.e.fonte(d.get("video")) if fundo == "video" else None
        pasta, nome = self.e.preparar_pasta(d.get("pasta")), self.e.nome_seguro(d.get("nome"))
        ext = d.get("saida") if d.get("saida") in ("mp4", "mkv") else "mp4"
        import fila

        def tarefa(ctx):
            ctx.progresso(1, "Preparando o vídeo")
            codec, _ = self._codec(ff, w, h, fps)
            dst = self.e.livre(pasta, nome + " - karaokê", ext)
            tmp = pasta / (".orfeu-" + secrets.token_hex(6) + "." + ext)
            with tempfile.TemporaryDirectory(prefix="orfeu-kar-") as t:
                (Path(t) / "letra.ass").write_text(ass, encoding="utf-8")
                ent = ["-stream_loop", "-1", "-i", str(fv)] if fv else ["-f", "lavfi", "-i", f"color=c={'0x00B140' if fundo == 'verde' else 'black'}:s={w}x{h}:r={fps}"]
                vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}," if fv else "") + "ass=letra.ass,format=yuv420p"
                som = [] if d.get("sem_audio") else ["-i", str(src)]
                cmd = [ff, "-nostdin", "-hide_banner", "-loglevel", "error", "-progress", "pipe:1", "-y", *ent, *som, "-map", "0:v:0", *(["-map", "1:a:0", "-c:a", "aac", "-b:a", "256k"] if som else ["-an"]),
                       "-vf", vf, *codec, "-t", f"{dur:.3f}", *(["-movflags", "+faststart"] if ext == "mp4" else []), str(tmp)]
                erro = Path(t) / "erro.txt"
                try:
                    with open(erro, "wb") as fe:
                        pr = subprocess.Popen(cmd, cwd=t, stdout=subprocess.PIPE, stderr=fe, text=True, errors="replace", creationflags=SEM_JANELA)
                        try:
                            for lin in pr.stdout:
                                if lin.startswith("out_time_us=") and lin[12:].strip().isdigit():
                                    ctx.checar_cancelamento()
                                    ctx.progresso(min(99, int(int(lin[12:]) / 10000 / dur)), "Gravando o vídeo")
                            pr.wait(60)
                        finally:
                            if pr.poll() is None:
                                pr.kill()
                                pr.wait()
                    if pr.returncode or not tmp.is_file():
                        raise RuntimeError("O vídeo falhou: " + erro.read_text(errors="replace")[-200:])
                    os.replace(tmp, dst)
                finally:
                    tmp.unlink(missing_ok=True)
            if d.get("abrir") and hasattr(os, "startfile"):
                os.startfile(str(pasta))
            return {"pasta": str(pasta), "arquivos": [{"arquivo": dst.name, "bytes": dst.stat().st_size}], "largura": w, "altura": h}
        return {"job": fila.enfileirar("Vídeo de karaokê", tarefa)}
