"""Medições temporais reais e histórico não destrutivo de masterização."""
import json
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

LINHA = re.compile(r'\bt:\s*([\d.]+)\s+TARGET:.*?\bM:\s*(-?[\d.]+)\s+S:\s*(-?[\d.]+)')


def curva(ff, fonte):
    r = subprocess.run([ff, '-nostdin', '-hide_banner', '-nostats', '-i', str(fonte),
                        '-map', '0:a:0', '-vn', '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True, errors='replace', timeout=900)
    if r.returncode:
        raise RuntimeError('Falha na curva de loudness: ' + r.stderr[-300:])
    pontos = []
    for m in LINHA.finditer(r.stderr):
        t, moment, short = map(float, m.groups())
        pontos.append([round(t, 3), moment if t >= .39 and moment > -100 else None,
                       short if t >= 2.99 and short > -100 else None])
    if not pontos:
        raise ValueError('Audio curto demais para curva EBU R128.')
    # Retém amostras de extremos por bloco, nunca inventa valores intermediários.
    passo = max(1, math.ceil(len(pontos) / 300))
    reduzidos = []
    for i in range(0, len(pontos), passo):
        bloco = pontos[i:i+passo]
        validos = [p for p in bloco if p[1] is not None]
        escolhidos = [bloco[0], bloco[-1]] if not validos else [min(validos,key=lambda p:p[1]), max(validos,key=lambda p:p[1])]
        reduzidos.extend(sorted({tuple(p) for p in escolhidos},key=lambda p:p[0]))
    return {'duracao_medida': pontos[-1][0], 'pontos': reduzidos,
            'unidade': 'LUFS', 'janela_m_s': .4, 'janela_s_s': 3, 'passo_max_s': passo/10}


def identidade(path):
    s = Path(path).stat()
    return [s.st_size, s.st_mtime_ns]


def salvar_historico(pasta, fonte_url, fonte, resultado_url, resultado, dados):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    registro = {**dados, 'fonte': fonte_url, 'url': resultado_url, 'quando': time.time(),
                'identidade_fonte': identidade(fonte), 'identidade_resultado': identidade(resultado)}
    dest = pasta / (Path(resultado).stem + '.json')
    fd, temp = tempfile.mkstemp(dir=pasta, prefix='.tmp-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(registro, f, ensure_ascii=False, allow_nan=False)
        os.replace(temp, dest)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return registro


def historico(pasta, resolver, limite=500):
    registros = []
    for p in Path(pasta).glob('qualidade_*.json'):
        try:
            r = json.loads(p.read_text(encoding='utf-8'))
            if identidade(resolver(r['fonte'])) != r['identidade_fonte']:
                continue
            if identidade(resolver(r['url'])) != r['identidade_resultado']:
                continue
            registros.append(r)
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return sorted(registros, key=lambda r:r['quando'], reverse=True)[:limite]


def registrar_calibracao_sintetica(app, profile):
    """Bounded synthetic numeric-only CAIN diagnostic; no library access."""
    from flask import jsonify, request
    from cain_diagnostico import calibrate
    @app.post("/api/qualidade/calibracao-cain-sintetica")
    def qualidade_calibracao_cain():
        try:
            d=request.get_json(silent=True)
            if not isinstance(d,dict) or set(d)-{"case","seed","manual"}:
                raise ValueError("Somente caso, semente e modo manual.")
            result=calibrate(profile,d.get("case","weak-impulses"),d.get("seed",37),d.get("manual",False))
            return jsonify(result)
        except (ValueError,TypeError,RuntimeError,OSError,subprocess.SubprocessError):
            return jsonify(erro="Calibração sintética indisponível ou entrada inválida."),422
