"""Gravações atômicas da galeria: preserva o arquivo anterior se a escrita falhar."""
import json
import os
import tempfile
from pathlib import Path


def salvar_texto(caminho, texto):
    destino = Path(caminho)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                         dir=destino.parent, prefix='.' + destino.name + '.',
                                         suffix='.tmp', delete=False) as f:
            temporario = f.name
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, destino)
    finally:
        if temporario is not None:
            try:
                os.unlink(temporario)
            except FileNotFoundError:
                pass


def salvar_json(caminho, dados, indent=1):
    salvar_texto(caminho, json.dumps(dados, ensure_ascii=False, indent=indent))
