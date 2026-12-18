# -*- coding: utf-8 -*-
"""
reparo.py - Auto-diagnostico e auto-reparo do ORFEU.
Verifica pastas, ffmpeg, arquivos de dados (JSON) e modulos.
Repara sozinho: recria pastas, conserta JSON corrompido (faz backup antes),
e reporta o que precisa de acao manual (ex: reinstalar dependencia).
"""

import os
import json
import time
import importlib

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
PASTAS = {
    "dados_aprendizado": DADOS,
    "orfeu_gerados": data_path(APP_DIR, "gerados"),
    "orfeu_uploads": data_path(APP_DIR, "uploads"),
    "orfeu_vozes": os.path.join(APP_DIR, "vozes"),
}
# arquivo json -> estrutura vazia valida (para reset se corromper)
JSONS = {
    "biblioteca.json": {"sons": []},
    "config.json": {},
    "vozes_criadas.json": {},
    "pronuncia.json": {},
    "presets.json": {},
    "clones.json": {},
}


def _ffmpeg_ok():
    try:
        import imageio_ffmpeg
        import subprocess
        r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-version"],
                           capture_output=True)
        return r.returncode == 0
    except Exception:
        return False


def diagnostico():
    itens = []
    for nome, caminho in PASTAS.items():
        itens.append({"item": "Pasta " + nome, "ok": os.path.isdir(caminho),
                      "detalhe": caminho})
    itens.append({"item": "FFmpeg (audio)", "ok": _ffmpeg_ok(), "detalhe": "codec/efeitos"})
    for mod, pip in [("flask", "flask"), ("piper", "piper-tts"), ("numpy", "numpy"),
                     ("imageio_ffmpeg", "imageio-ffmpeg")]:
        try:
            importlib.import_module(mod)
            ok = True
        except Exception:
            ok = False
        itens.append({"item": "Modulo " + pip, "ok": ok,
                      "detalhe": "obrigatorio" if not ok else "ok"})
    for arq, _ in JSONS.items():
        p = os.path.join(DADOS, arq)
        if not os.path.exists(p):
            itens.append({"item": "Dados " + arq, "ok": True, "detalhe": "vazio (normal)"})
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                json.load(f)
            itens.append({"item": "Dados " + arq, "ok": True, "detalhe": "integro"})
        except Exception:
            itens.append({"item": "Dados " + arq, "ok": False, "detalhe": "CORROMPIDO"})
    legacy=os.path.join(DADOS,"projetos.json")
    if os.path.isfile(legacy):
        try:
            with open(legacy,encoding="utf-8") as f:json.load(f)
            itens.append({"item":"Projetos JSON legado","ok":True,"detalhe":"Preservado para rollback"})
        except (ValueError,OSError):
            itens.append({"item":"Projetos JSON legado","ok":False,"detalhe":"Inválido; não resetado automaticamente"})
    db=os.path.join(DADOS,"projetos.sqlite3")
    if os.path.isfile(db):
        try:
            import sqlite3
            from contextlib import closing
            from pathlib import Path
            with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
                check=conn.execute("PRAGMA quick_check").fetchone()[0]
            itens.append({"item":"Projetos SQLite","ok":check=="ok","detalhe":check})
        except (OSError,sqlite3.Error) as e:
            itens.append({"item":"Projetos SQLite","ok":False,"detalhe":"Falha; arquivo preservado"})
    mot = os.path.join(APP_DIR, "motores")
    for eng, marca in [("ACE-Step-1.5", "pyproject.toml"), ("YuE", "requirements.txt")]:
        baixado = os.path.exists(os.path.join(mot, eng, marca))
        itens.append({"item": "Motor " + eng, "ok": True,
                      "detalhe": "baixado" if baixado else "ausente (opcional)"})
    return itens


def reparar():
    acoes = []
    for nome, caminho in PASTAS.items():
        if not os.path.isdir(caminho):
            os.makedirs(caminho, exist_ok=True)
            acoes.append("Recriei a pasta " + nome)
    os.makedirs(DADOS, exist_ok=True)
    for arq, vazio in JSONS.items():
        p = os.path.join(DADOS, arq)
        if not os.path.exists(p):
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                json.load(f)
        except Exception:
            bak = p + ".corrompido_" + str(int(time.time()))
            try:
                os.rename(p, bak)
            except Exception:
                pass
            with open(p, "w", encoding="utf-8") as f:
                json.dump(vazio, f, ensure_ascii=False, indent=2)
            acoes.append("Consertei {} (backup salvo, resetado)".format(arq))
    if not acoes:
        acoes.append("Nada a reparar — tudo saudavel.")
    return acoes


def reparo_silencioso():
    """Chamado no startup: garante pastas e conserta JSON quebrado sem alarde."""
    try:
        reparar()
    except Exception:
        pass
