# -*- coding: utf-8 -*-
"""Aceita qualquer arquivo de áudio ou vídeo e extrai letra de documentos de texto.

O que o ORFEU já lê segue intacto. O que ele não lê (ex.: .caf, .3gp, .amr) vira
FLAC sem perda numa pasta de entrada própria; o arquivo da pessoa nunca é tocado.
"""
import os
import re
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from qualidade_sonora import EXTENSOES

LIMITE = 500 * 1024 * 1024
DOCUMENTOS = {".txt", ".doc", ".docx", ".pdf", ".rtf", ".odt", ".md", ".lrc", ".srt", ".html", ".htm", ".xls", ".xlsx", ".ppt", ".pptx", ".csv"}
LETRAS = {".txt", ".lrc", ".srt", ".md", ".docx"}
_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def nome_limpo(nome, limite=120):
    nome = re.sub(r"[\x00-\x1f\x7f<>:\"/\\|?*]", "", os.path.basename(str(nome or ""))).strip(" .")
    base, ext = os.path.splitext(nome)
    return (base[:limite] or "arquivo") + ext[:12].lower()


def converter(ffmpeg, origem, destino, taxa=None, canais=None, limite_s=None, tempo=1800):
    """Decodifica só a primeira trilha de áudio. Erra com mensagem clara se não houver som."""
    origem, destino = Path(origem), Path(destino)
    parcial = destino.with_name(destino.stem + ".parcial" + destino.suffix)
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(origem), "-map", "0:a:0", "-vn", "-sn", "-dn"]
    if limite_s:
        cmd += ["-t", str(float(limite_s))]
    if taxa:
        cmd += ["-ar", str(int(taxa))]
    if canais:
        cmd += ["-ac", str(int(canais))]
    if destino.suffix == ".wav":
        cmd += ["-c:a", "pcm_s16le"]
    try:
        r = subprocess.run(cmd + [str(parcial)], capture_output=True, timeout=tempo, creationflags=_JANELA)
        if r.returncode or not parcial.is_file() or parcial.stat().st_size < 100:
            raise ValueError("Não encontrei som neste arquivo.")
        os.replace(parcial, destino)
    finally:
        if parcial.exists():
            parcial.unlink()
    return destino


def preparar(ffmpeg, caminho, pasta):
    """Devolve um caminho que a fila aceita: o próprio arquivo ou uma cópia convertida."""
    p = Path(caminho)
    ext = p.suffix.lower()
    if ext in EXTENSOES:
        return p
    if ext in DOCUMENTOS:
        raise ValueError("Documento de texto só entra como letra de música.")
    destino = Path(pasta) / (nome_limpo(p.stem) + ".flac")
    destino.parent.mkdir(parents=True, exist_ok=True)
    return converter(ffmpeg, p, destino)


def _decodificar(bruto):
    for nome in ("utf-8-sig", "utf-16") if bruto[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return bruto.decode(nome)
        except UnicodeDecodeError:
            continue
    raise ValueError("Não consegui ler este texto.")


def texto_da_letra(nome, bruto):
    """TXT, LRC, SRT, MD e DOCX. Tira só as marcas de tempo; o resto fica como está."""
    ext = os.path.splitext(str(nome or ""))[1].lower()
    if ext not in LETRAS:
        raise ValueError("Para letra, use um arquivo de texto (TXT, LRC, SRT ou DOCX).")
    if len(bruto) > 4 * 1024 * 1024:
        raise ValueError("Arquivo de letra grande demais.")
    if ext == ".docx":
        import io
        with zipfile.ZipFile(io.BytesIO(bruto)) as z:
            if z.getinfo("word/document.xml").file_size > 8 * 1024 * 1024:
                raise ValueError("Documento grande demais para ser uma letra.")
            xml = z.read("word/document.xml")
        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
            raise ValueError("Documento inválido.")
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        linhas = []
        for par in ElementTree.fromstring(xml).iter(w + "p"):
            linhas.append("".join("\n" if e.tag == w + "br" else (e.text or "") for e in par.iter() if e.tag in (w + "t", w + "br")))
        texto = "\n".join(linhas)
    else:
        texto = _decodificar(bruto)
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    if ext == ".lrc":
        texto = "\n".join(re.sub(r"(\[\d{1,3}:\d{2}(?:[.:]\d{1,3})?\]|<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>)", "", l).strip()
                          for l in texto.split("\n") if not re.match(r"^\[(ti|ar|al|by|offset|length|re|ve):", l.strip(), re.I))
    elif ext == ".srt":
        blocos = [[l for l in b.split("\n") if l.strip()] for b in re.split(r"\n\s*\n", texto)]
        texto = "\n".join("\n".join(l for i, l in enumerate(b) if "-->" not in l and not (i == 0 and l.strip().isdigit())) for b in blocos)
    texto = texto.strip()
    if not texto:
        raise ValueError("O arquivo de letra está vazio.")
    return texto[:200000]
