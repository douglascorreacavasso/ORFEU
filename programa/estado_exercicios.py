"""Recuperação de exercícios com áudio ausente; sem iniciar motores."""
from pathlib import Path

CHAVES = ('ex1', 'ex2', 'ex3', 'ex4')


def audio_presente(pasta, nome):
    if not isinstance(nome, str) or not nome:
        return False
    base = Path(pasta)
    cam = base / nome
    try:
        return cam.resolve().parent == base.resolve() and cam.is_file() and cam.stat().st_size > 0
    except OSError:
        return False


def reparar_audios(it, pasta):
    """Limpa resultados obsoletos somente quando o arquivo registrado sumiu."""
    reparados = []
    for chave in CHAVES:
        e = it.get(chave, {})
        if e.get('arquivo') and not audio_presente(pasta, e['arquivo']):
            for campo in ('arquivo', 'medida', 'analise', 'karaoke', 'medida_erro',
                          'analise_erro', 'erro', 'tentativas', 'refeito', 'pulado'):
                e.pop(campo, None)
            reparados.append(chave)
    return reparados


def audios_referenciados_presentes(it, pasta):
    return all(not it.get(k, {}).get('arquivo') or audio_presente(pasta, it[k]['arquivo'])
               for k in CHAVES)
