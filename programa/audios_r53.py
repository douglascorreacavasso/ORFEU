# -*- coding: utf-8 -*-
"""Áudios: roteiro com várias vozes, interpretação por frase e locução pronta para a montagem.

A fala sai dos motores que o computador já tem (Piper, XTTS e vozes clonadas), num processo à parte.
Aqui a interpretação vira ajuste de som de verdade: ritmo, tom, volume, variação e pausas.
A mistura e a gravação dos arquivos continuam no arranjo.py e no estudio_r53.py.
"""
import atexit
import hashlib
import json
import math
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path

SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TAXA = 48000
LIMITE_S = 300          # o arranjo mistura até 5 minutos
VERSAO = 1              # muda a chave das falas guardadas quando a conta muda
PERFIS = ("Propaganda", "Anúncio circense", "Documentário", "Mistério e suspense", "Terror", "Narração cinematográfica", "Romance e melancolia",
          "Humor e descontração", "Jornalismo", "Audiolivro", "Personalizado")
# vel: ritmo (vezes); tom: semitons; db: volume; expr: variação do motor (0 a 100); graves e agudos em dB
NEUTRO = {"vel": 1.0, "tom": 0.0, "db": 0.0, "expr": 50.0, "graves": 0.0, "agudos": 0.0}
EMOCOES = {
    "Neutra": {}, "Curiosa": {"vel": 1.03, "tom": .7, "expr": 72, "agudos": 1}, "Acolhedora": {"vel": .94, "tom": -.4, "db": -.5, "expr": 55, "graves": 2},
    "Suave": {"vel": .9, "tom": -.2, "db": -3, "expr": 40, "agudos": -2}, "Alegre": {"vel": 1.07, "tom": 1.1, "db": 1.5, "expr": 80, "agudos": 2},
    "Mistério": {"vel": .85, "tom": -1.2, "db": -3, "expr": 45, "graves": 3, "agudos": -2}, "Melancolia": {"vel": .84, "tom": -.9, "db": -2.5, "expr": 35, "agudos": -1.5},
    "Energia": {"vel": 1.12, "tom": .8, "db": 3, "expr": 85, "agudos": 2.5}, "Séria": {"vel": .96, "tom": -.7, "expr": 35, "graves": 1}, "Tensa": {"vel": 1.06, "tom": .4, "db": 1, "expr": 70, "graves": -1.5},
    "Romântica": {"vel": .9, "tom": -.5, "db": -1.5, "expr": 55, "graves": 2}, "Medo": {"vel": 1.05, "tom": .9, "db": -2, "expr": 90}, "Autoridade": {"vel": .95, "tom": -1, "db": 2, "expr": 40, "graves": 2.5},
    "Ironia": {"vel": .97, "tom": .5, "expr": 85}, "Surpresa": {"vel": 1.06, "tom": 1.5, "db": 1.5, "expr": 90, "agudos": 1}, "Calma": {"vel": .88, "tom": -.4, "db": -1.5, "expr": 35},
}
# (pergunta, exclamação, última frase, comum)
AUTO = {
    "Propaganda": ("Curiosa", "Alegre", "Suave", "Acolhedora"), "Anúncio circense": ("Surpresa", "Energia", "Energia", "Alegre"), "Documentário": ("Curiosa", "Séria", "Calma", "Séria"),
    "Mistério e suspense": ("Tensa", "Surpresa", "Mistério", "Mistério"), "Terror": ("Medo", "Medo", "Mistério", "Tensa"), "Narração cinematográfica": ("Mistério", "Energia", "Autoridade", "Autoridade"),
    "Romance e melancolia": ("Romântica", "Romântica", "Melancolia", "Romântica"), "Humor e descontração": ("Ironia", "Alegre", "Ironia", "Alegre"), "Jornalismo": ("Séria", "Séria", "Séria", "Neutra"),
    "Audiolivro": ("Curiosa", "Surpresa", "Calma", "Neutra"), "Personalizado": ("Neutra", "Neutra", "Neutra", "Neutra"),
}
MARCAS = ("pausa", "pronuncia", "tom", "volume", "emocao", "direcao")


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")


def _num(v, lo, hi, nome="Valor"):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError(nome + " fora do limite.")
    return v


def _txt(v, n, nome="Texto"):
    if not isinstance(v, str) or len(v) > n:
        raise ValueError(nome + " inválido ou comprido demais.")
    return v


def validar(p):
    """Confere o projeto inteiro. A montagem só tem a forma conferida; o motor do arranjo valida de novo ao misturar."""
    if not isinstance(p, dict):
        raise ValueError("Projeto inválido.")
    _txt(p.get("titulo"), 120, "Título")
    if p.get("perfil") not in PERFIS:
        raise ValueError("Perfil inválido.")
    vozes, falas = p.get("vozes"), p.get("falas")
    if not isinstance(vozes, list) or not 1 <= len(vozes) <= 16 or not isinstance(falas, list) or len(falas) > 500:
        raise ValueError("O roteiro aceita até 16 vozes e 500 falas.")
    ids = []
    for v in vozes:
        if not re.fullmatch(r"V[1-9]\d?", str(v.get("id"))) or v["id"] in ids:
            raise ValueError("Voz inválida.")
        ids.append(v["id"])
        _txt(v.get("nome"), 100, "Nome da voz")
        _txt(v.get("fonte", ""), 300, "Voz")
        for k, lo, hi in (("ritmo", -50, 50), ("tom", -12, 12), ("volume", -24, 12)):
            _num(v.get(k, 0), lo, hi, "Ajuste da voz")
    vistos = set()
    for f in falas:
        i = str(f.get("id"))
        if not re.fullmatch(r"[a-z0-9]{1,24}", i) or i in vistos:
            raise ValueError("Fala inválida.")
        vistos.add(i)
        t = _txt(f.get("texto"), 3000, "Texto da fala")
        if not isinstance(f.get("vozes"), list) or not f["vozes"] or len(set(f["vozes"])) != len(f["vozes"]) or not set(f["vozes"]) <= set(ids):
            raise ValueError("Escolha a voz de cada fala.")
        if _num(f.get("inicio"), 0, 86400, "Tempo") >= _num(f.get("fim"), 0, 86400, "Tempo"):
            raise ValueError("O fim da fala precisa vir depois do início.")
        if not isinstance(f.get("solta", False), bool):
            raise ValueError("Tempo inválido.")
        marcas = f.get("marcas", [])
        if not isinstance(marcas, list) or len(marcas) > 60:
            raise ValueError("Marcações inválidas.")
        for m in marcas:
            if m.get("tipo") not in MARCAS or type(m.get("de")) is not int or type(m.get("ate")) is not int or not 0 <= m["de"] <= m["ate"] <= len(t):
                raise ValueError("Marcação fora do texto.")
            if m["tipo"] == "pausa":
                _num(m.get("valor"), .05, 20, "Pausa")
            elif m["tipo"] == "tom":
                _num(m.get("valor"), -12, 12, "Tom")
            elif m["tipo"] == "volume":
                _num(m.get("valor"), -24, 12, "Volume")
            elif m["tipo"] == "emocao":
                if not isinstance(m.get("valor"), dict) or not 1 <= len(m["valor"]) <= 6:
                    raise ValueError("Emoção inválida.")
                for k, x in m["valor"].items():
                    if k not in EMOCOES:
                        raise ValueError("Emoção desconhecida.")
                    _num(x, 0, 100, "Emoção")
            else:
                _txt(m.get("valor"), 300, "Marcação")
    if len(json.dumps(p, ensure_ascii=False)) > 4 << 20:
        raise ValueError("Projeto grande demais.")
    return p


def idioma_do_nome(nome):
    """As vozes da biblioteca levam o idioma entre parênteses no nome."""
    from vozes_r53 import IDIOMAS
    return next((i for i, t in IDIOMAS.items() if f"({t})" in nome.lower()), "pt")


def situacao(texto, ultima):
    t = texto.strip()
    return "pergunta" if t.endswith("?") else "exclamacao" if t.endswith("!") else "ultima" if ultima else "comum"


def emocao_auto(texto, perfil, ultima=False, gosto=None):
    """Emoção pela pontuação e pelo lugar da frase. O que a pessoa escolheu duas vezes ou mais passa na frente."""
    s = situacao(texto, ultima)
    votos = ((gosto or {}).get(perfil) or {}).get(s) or {}
    melhor = max(votos, key=votos.get, default=None)
    if melhor in EMOCOES and votos[melhor] >= 2:
        return melhor
    return dict(zip(("pergunta", "exclamacao", "ultima", "comum"), AUTO[perfil]))[s]


DIRECOES = (
    (r"sussurr|cochich", "sussurro", {"db": -8, "vel": .92, "agudos": -1, "expr": 30}), (r"voz baixa|baixinho|mais baixo|\bbaixo\b|em baixa|diminu", "voz baixa", {"db": -6}),
    (r"\bfort|voz alta|mais alto|grit|\balto\b|aument", "voz forte", {"db": 4}), (r"energia|empolga|anima|vibra", "com energia", {"db": 2.5, "vel": 1.08, "tom": .6, "expr": 80}),
    (r"devagar|lent|calm|arrast|sem pressa", "devagar", {"vel": .86}), (r"rapid|depressa|acelera|ligeir", "rápido", {"vel": 1.15}), (r"\bgrave|grossa", "mais grave", {"tom": -1.5, "graves": 2}),
    (r"agud|\bfina", "mais agudo", {"tom": 1.5}), (r"sorri|alegr|feliz", "sorrindo", {"tom": .8, "agudos": 1.5, "vel": 1.04}), (r"trist|chor|melanc", "triste", {"tom": -.8, "vel": .88, "db": -2}),
    (r"seri[oa]|firme|autorid", "firme", {"tom": -.7, "graves": 1.5}), (r"suave|docil|doce|carinh|delicad", "suave", {"db": -2.5, "vel": .93, "agudos": -1}),
)


def _ler_direcao(t):
    nomes, a = [], {}
    for rx, nome, efeito in DIRECOES:
        if re.search(rx, t):
            nomes.append(nome)
            for k, v in efeito.items():
                a[k] = a.get(k, 1) * v if k == "vel" else v if k == "expr" else a.get(k, 0) + v
    return nomes, a


def direcao(texto):
    """Direção escrita à mão: o que o programa sabe atender. Devolve começo, fim e o que entendeu, para a tela mostrar."""
    t = _sem_acento(texto)
    m = re.search(r"\b(termin\w*|acab\w*|no fim|no final|depois|ate)\b", t)
    if m:
        (n1, a), (n2, b) = _ler_direcao(t[:m.start()]), _ler_direcao(t[m.start():])
        if n2:
            return a, b, (["começa " + ", ".join(n1)] if n1 else []) + ["termina " + ", ".join(n2)]
        return a, a, n1
    n, a = _ler_direcao(t)
    return a, a, n


def _somar(base, extra, peso=1.0):
    r = dict(base)
    for k, v in (extra or {}).items():
        r[k] = r[k] * (1 + (v - 1) * peso) if k == "vel" else r[k] + (v - 50) * peso if k == "expr" else r[k] + v * peso
    return r


def _emocoes(base, pesos):
    """Mistura de emoções: cada uma entra com o seu peso; acima de 100% somados, divide."""
    total = max(100.0, float(sum(pesos.values())))
    for nome, x in pesos.items():
        base = _somar(base, EMOCOES[nome], x / total)
    return base


def pedacos(fala, voz, perfil, automatica=True, ultima=False, gosto=None):
    """Corta a frase só onde alguma marcação muda o som. Cada pedaço leva o texto a falar, os ajustes e a pausa que vem depois."""
    t, marcas = fala["texto"], fala.get("marcas") or []
    base = _somar(NEUTRO, {"vel": 1 + voz.get("ritmo", 0) / 100, "tom": voz.get("tom", 0), "db": voz.get("volume", 0)})
    n = max(1, len(t))
    inteiras = [m for m in marcas if m["tipo"] == "emocao" and m["de"] == 0 and m["ate"] >= len(t.rstrip())]
    if inteiras:
        base = _emocoes(base, inteiras[-1]["valor"])
    elif automatica:
        base = _emocoes(base, {emocao_auto(t, perfil, ultima, gosto): 100})
    parciais = [m for m in marcas if m not in inteiras and m["ate"] > m["de"]]
    for m in marcas:
        # tom, volume ou direção sem trecho escolhido valem para a frase toda
        if m["ate"] == m["de"] and m["tipo"] in ("tom", "volume", "direcao"):
            parciais.append({**m, "de": 0, "ate": len(t)})
    cortes = {0, len(t)}
    for m in parciais:
        cortes |= {m["de"], m["ate"]}
        if m["tipo"] == "direcao":
            a, b, _ = direcao(m["valor"])
            if a != b:        # começa de um jeito e termina de outro: a troca é aos poucos, palavra por palavra em até 4 partes
                palavras = [x.start() for x in re.finditer(r"(?<=\s)\S", t[m["de"]:m["ate"]])]
                partes = min(4, len(palavras) + 1)
                cortes |= {m["de"] + palavras[round(len(palavras) * k / partes) - 1] for k in range(1, partes) if palavras}
    pausas = {}
    for m in marcas:
        if m["tipo"] == "pausa":
            pausas[m["ate"]] = pausas.get(m["ate"], 0) + float(m["valor"])
            cortes.add(m["ate"])
    cortes, saida = sorted(cortes), []
    for de, ate in zip(cortes[:-1], cortes[1:]):
        a, fala_txt = dict(base), None
        meio = (de + ate) / 2
        for m in parciais:
            if not m["de"] <= meio <= m["ate"]:
                continue
            k = m["tipo"]
            if k == "tom":
                a["tom"] += m["valor"]
            elif k == "volume":
                a["db"] += m["valor"]
            elif k == "emocao":
                a = _emocoes(a, m["valor"])
            elif k == "direcao":
                x, y, _ = direcao(m["valor"])
                u = (meio - m["de"]) / max(1, m["ate"] - m["de"])
                a = _somar(_somar(a, x, 1 - u), y, u) if x != y else _somar(a, x)
            elif k == "pronuncia":
                fala_txt = m["valor"] if de == m["de"] else ""
        a = {"vel": round(max(.6, min(1.6, a["vel"])), 3), "tom": round(max(-12, min(12, a["tom"])), 2), "db": round(max(-30, min(15, a["db"])), 2),
             "expr": round(max(0, min(100, a["expr"]))), "graves": round(max(-6, min(6, a["graves"])), 1), "agudos": round(max(-6, min(6, a["agudos"])), 1)}
        saida.append({"texto": t[de:ate] if fala_txt is None else fala_txt, "a": a, "pausa": pausas.get(ate, 0)})
    # pontuação solta e ajustes iguais ficam no pedaço anterior: menos emendas, fala mais natural
    juntos = []
    for p in saida:
        u = juntos[-1] if juntos else None
        if u and not u["pausa"] and (u["a"] == p["a"] or not re.search(r"\w", p["texto"])):
            u["texto"] += p["texto"]
            u["pausa"] = p["pausa"]
        else:
            juntos.append(p)
    if 0 in pausas:
        juntos.insert(0, {"texto": "", "a": base, "pausa": pausas[0]})
    return juntos if n else []


def atividade(x, taxa=TAXA, junta=.3):
    """Onde há fala, em milissegundos. É o que manda a trilha baixar."""
    import numpy as np
    passo = taxa // 50
    m = np.abs(x if x.ndim == 1 else x.max(axis=1))
    m = m[:len(m) // passo * passo].reshape(-1, passo).max(axis=1) if len(m) >= passo else np.zeros(0)
    if not len(m) or m.max() < .003:
        return []
    on = np.flatnonzero(m > max(.003, m.max() * .03))
    faixas = []
    for i in on:
        if faixas and (i - faixas[-1][1]) * .02 <= junta:
            faixas[-1][1] = i
        else:
            faixas.append([i, i])
    return [[int(a * 20), int((b + 1) * 20)] for a, b in faixas]


class Processo:
    """O programa instalado não carrega os motores de voz; quem fala é o Python configurado para isso, num processo à parte.
    Fica aberto entre um pedido e outro e fecha sozinho depois de um tempo parado, para devolver a memória."""
    OCIOSO = 150

    def __init__(self, dados):
        self.dados = Path(dados)
        self.p, self.relogio, self.trava = None, None, threading.RLock()
        self.script = Path(__file__).resolve().parent / "speech_worker_src" / "fala_worker_r53.py"

    def _config(self, nome, esquema):
        p = self.dados / nome
        try:
            if p.is_symlink() or p.stat().st_size > 16384:
                return None
            c = json.loads(p.read_text(encoding="utf-8-sig"))
            py = Path(c["python"])
            return c if c.get("schema") == esquema and c.get("enabled") is True and py.is_absolute() and py.is_file() else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def piper(self):
        """(python, sha esperado, pasta dos modelos)"""
        c = self._config("r5_speech_runtime.json", "orfeu-hybrid-speech-local/1")
        if c and Path(c.get("models", "")).is_dir():
            return c["python"], c.get("python_sha256"), Path(c["models"])
        import importlib.util
        if not getattr(sys, "frozen", False) and importlib.util.find_spec("piper"):
            import motor_voz as MV
            return sys.executable, None, Path(MV.VOZES_DIR)
        return None

    def xtts(self):
        c = self._config("r27_voice_runtime.json", "orfeu-local-xtts/1")
        m = Path(c.get("model", "")) if c else None
        return (c["python"], c.get("python_sha256"), m) if c and (m / "model.pth").is_file() and (m / "tos_agreed.txt").is_file() else None

    def _abrir(self, python, sha):
        if self.p and self.p.poll() is None and self.p.python == python:
            return
        self.fechar()
        if sha:
            h = hashlib.sha256()
            with open(python, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
            if h.hexdigest() != sha:
                raise ValueError("O Python dos motores de voz mudou desde a configuração. Refaça a configuração em Motores.")
        registro = self.dados / "audios_r53" / "motor.log"
        registro.parent.mkdir(parents=True, exist_ok=True)
        with open(registro, "wb") as erro:
            self.p = subprocess.Popen([str(python), "-B", str(self.script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=erro, cwd=str(self.script.parent), creationflags=SEM_JANELA, env={**os.environ, "PYTHONUTF8": "1"})
        self.p.python = python

    def pedir(self, caminho, pedido, limite=300):
        python, sha = caminho[:2]
        with self.trava:
            self._descansar(None)
            self._abrir(python, sha)
            resposta, p = [], self.p
            leitor = threading.Thread(target=lambda: resposta.append(p.stdout.readline()), daemon=True)
            leitor.start()
            try:
                p.stdin.write(json.dumps(pedido).encode() + b"\n")
                p.stdin.flush()
            except OSError:
                pass
            leitor.join(limite)
            if not resposta or not resposta[0]:
                self.fechar()
                raise ValueError("O motor de voz demorou demais e foi fechado. Tente de novo." if not resposta else "O motor de voz fechou sozinho. Pode ter faltado memória.")
            self._descansar(self.OCIOSO)
            r = json.loads(resposta[0])
            if not r["ok"]:
                raise ValueError(r["erro"] if r["tipo"] in ("ValueError", "MemoryError") else "O motor de voz não conseguiu falar: " + r["tipo"] + ".")

    def _descansar(self, s):
        if self.relogio:
            self.relogio.cancel()
        self.relogio = None
        if s:
            self.relogio = threading.Timer(s, self._ocioso)
            self.relogio.daemon = True
            self.relogio.start()

    def _ocioso(self):
        if self.trava.acquire(blocking=False):
            try:
                self.fechar()
            finally:
                self.trava.release()

    def fechar(self):
        p, self.p = self.p, None
        if p and p.poll() is None:
            try:
                p.stdin.close()
                p.wait(3)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()


class Motor:
    """Ponte para os motores de fala que o computador já tem. Um pedido por vez."""

    def __init__(self, bib):
        self.bib, self.trava = bib, threading.Lock()
        self.proc = Processo(bib.dados)
        atexit.register(self.proc.fechar)

    def vozes(self):
        import aprendizado as AP
        import motor_voz as MV
        r, pp, xt = [], self.proc.piper(), self.proc.xtts()
        nomes = {v["chave"]: v["nome"] for v in MV.VOZES_PRONTAS}
        if pp:
            for p in sorted(pp[2].glob("*.onnx"), key=lambda p: (not p.stem.startswith("pt"), "faber" not in p.stem, p.stem)):
                if p.with_name(p.name + ".json").is_file():
                    r.append({"fonte": "piper:" + p.stem, "nome": nomes.get(p.stem, p.stem.replace("_", " ").replace("-", " ")).split(" - ")[0], "grupo": "Vozes prontas", "idioma": p.stem[:2]})
        if xt:
            r += [{"fonte": "xtts:" + v["chave"], "nome": v["nome"].split(" - ")[0], "grupo": "Vozes prontas mais naturais", "idioma": "pt"} for v in MV.vozes_xtts()]
        for nome, refs in AP.carregar_clones().items():
            if any(os.path.exists(x) for x in refs):
                r.append({"fonte": "clone:" + nome, "nome": nome, "grupo": "Vozes da biblioteca", "idioma": idioma_do_nome(nome), "indisponivel": "" if xt else "O motor de clonagem não está configurado."})
        return r

    def _wav(self, texto, fonte, a, q):
        """Um pedaço cru, do jeito que o motor devolve. Diz o ritmo que o motor já aplicou."""
        import motor_voz as MV
        tipo, _, chave = fonte.partition(":")
        texto = re.sub(r"\s+", " ", texto).strip()
        if tipo == "piper":
            c = self.proc.piper()
            m = c and c[2] / (chave + ".onnx")
            if not c or not re.fullmatch(r"[\w-]+", chave) or not m.is_file():
                raise ValueError("A voz escolhida não está mais neste computador. Escolha outra.")
            dura = max(.65, min(1.6, 1 / a["vel"]))
            self.proc.pedir(c, {"motor": "piper", "modelo": str(m), "texto": texto, "duracao": round(dura, 3), "ruido": round(.4 + a["expr"] / 100 * .6, 3), "saida": str(q)})
            return 1 / dura
        c = self.proc.xtts()
        if not c or tipo not in ("xtts", "clone"):
            raise ValueError("Esta voz precisa do motor de clonagem, que não está configurado aqui.")
        extra, idioma = {"pessoa": chave}, "pt"
        if tipo == "clone":
            import aprendizado as AP
            refs = [str(x) for x in AP.carregar_clones().get(chave, []) if os.path.exists(x)][:6]
            if not refs:
                raise ValueError("Esta voz não tem amostras guardadas.")
            extra, idioma = {"refs": refs}, idioma_do_nome(chave)
        import numpy as np
        import soundfile as sf
        partes = []
        for n, f in enumerate(MV._frases_xtts(texto) or [texto]):        # frase por frase, sem o ponto final, que o motor às vezes lê em voz alta
            p = q.with_suffix(f".{n}.wav")
            self.proc.pedir(c, {"motor": "xtts", "modelo": str(c[2]), "texto": f, "idioma": idioma, "ritmo": a["vel"], "saida": str(p), **extra})
            MV._cortar_alucinacao(str(p), f)
            y, sr = sf.read(p, dtype="float32")
            partes += [y, np.zeros(int(.25 * sr), np.float32)]
        sf.write(q, np.concatenate(partes[:-1]), sr)
        return a["vel"]

    def falar(self, partes, fonte, alvo_s, destino):
        """Junta os pedaços, aplica os ajustes e grava mono 48 kHz. Se passar pouco do tempo marcado, acelera até 15%."""
        import numpy as np
        import soundfile as sf
        import aprendizado as AP
        try:
            import texto_pt as TPT
            preparar = TPT.preparar
        except ImportError:
            preparar = str
        ff, sons = self.bib.audios.ffmpeg(), []
        falados = [p for p in partes if re.search(r"\w", p["texto"])]
        if not falados:
            raise ValueError("Escreva o texto desta fala.")
        with self.trava, tempfile.TemporaryDirectory(prefix="orfeu-fala-") as pasta:
            for n, p in enumerate(partes):
                if p in falados:
                    a = p["a"]
                    cru = Path(pasta) / f"{n}.cru.wav"
                    feito = self._wav(preparar(AP.aplicar_pronuncia(p["texto"])), fonte, a, cru)
                    f, q = 2 ** (a["tom"] / 12), Path(pasta) / f"{n}.wav"
                    af = ["aresample=48000"]
                    ritmo = a["vel"] / feito / f        # o tom muda pela taxa; o atempo devolve a duração
                    if a["tom"]:
                        af.append(f"asetrate={TAXA * f:.3f},aresample={TAXA}")
                    if abs(ritmo - 1) > .004:
                        af.append(f"atempo={max(.5, min(2, ritmo)):.5f}")
                    af += [x for x in (a["graves"] and f"bass=g={a['graves']}:f=180", a["agudos"] and f"treble=g={a['agudos']}:f=4500") if x]
                    r = subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-i", str(cru), "-af", ",".join(af), "-ac", "1", "-c:a", "pcm_f32le", str(q)], capture_output=True, text=True, errors="replace", timeout=300, creationflags=SEM_JANELA)
                    if r.returncode:
                        raise ValueError("Não consegui preparar esta fala: " + r.stderr[-120:])
                    y, _ = sf.read(q, dtype="float32")
                    fala = np.flatnonzero(np.abs(y) > .004)
                    if not len(fala):
                        raise ValueError("O motor de voz devolveu silêncio. Tente outra voz.")
                    y = y[max(0, fala[0] - 480):fala[-1] + 2400]
                    # mesmo volume de partida para todas as vozes; a emoção mexe a partir daí
                    nivel = float(np.sqrt(np.mean(y[np.abs(y) > .01] ** 2))) if (np.abs(y) > .01).any() else .1
                    y = y * (.13 / nivel) * 10 ** (a["db"] / 20)
                    r_ = min(240, len(y) // 2)
                    y[:r_] *= np.linspace(0, 1, r_)
                    y[-r_:] *= np.linspace(1, 0, r_)
                    sons.append(y)
                    if n + 1 < len(partes) and not p["pausa"]:
                        sons.append(np.zeros(1440, np.float32))
                if p["pausa"]:
                    sons.append(np.zeros(int(p["pausa"] * TAXA), np.float32))
            x = np.concatenate(sons)
            pico = float(np.abs(x).max())
            if pico > .89:           # só o que passaria do teto é amansado
                x = np.where(np.abs(x) > .7, np.sign(x) * (.7 + .19 * np.tanh((np.abs(x) - .7) / .19)), x).astype(np.float32)
            passa = len(x) / TAXA / alvo_s if alvo_s else 1
            cru, tmp = Path(pasta) / "junto.wav", Path(str(destino) + ".parcial.wav")
            sf.write(cru, x, TAXA, subtype="FLOAT")
            r = subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-i", str(cru), *(["-af", f"atempo={min(1.15, passa):.5f}"] if passa > 1.01 else []), "-c:a", "pcm_s24le", str(tmp)], capture_output=True, text=True, errors="replace", timeout=300, creationflags=SEM_JANELA)
            if r.returncode:
                tmp.unlink(missing_ok=True)
                raise ValueError("Não consegui gravar esta fala.")
            os.replace(tmp, destino)


class Audios:
    def __init__(self, bib, ffmpeg):
        self.bib, self.ffmpeg, self.motor = bib, ffmpeg, Motor(bib)
        self.pasta = bib.dados / "audios_r53"
        self.trava = threading.RLock()

    # ------------------------------------------------------------ projetos
    def _arq(self, i):
        if not re.fullmatch(r"[0-9a-f]{16}", str(i)):
            raise ValueError("Projeto inválido.")
        return self.pasta / (i + ".json")

    def _gravar(self, p, d):
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix("." + secrets.token_hex(4) + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)

    def listar(self):
        r = []
        for p in self.pasta.glob("*.json") if self.pasta.is_dir() else []:
            if re.fullmatch(r"[0-9a-f]{16}", p.stem):
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                    r.append({"id": p.stem, "titulo": d["titulo"], "falas": len(d["falas"]), "capa": d.get("capa") or "", "quando": p.stat().st_mtime})
                except (OSError, ValueError, KeyError):
                    continue
        r.sort(key=lambda x: -x["quando"])
        return {"projetos": r, "perfis": PERFIS, "emocoes": list(EMOCOES), "gosto": self.gosto(), "auto": AUTO, "antigo": self._antigo() if not r else None}

    def _antigo(self):
        """Rascunho feito na tela antiga: abre aqui como projeto novo, sem apagar o de lá."""
        p = self.bib.dados / "roteiro-draft-r5.json"
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        perfil = {"Propaganda comercial": "Propaganda"}.get(d.get("profile"), d.get("profile"))
        falas = []
        for s in d.get("segments", []):
            marcas = []
            for m in s.get("marks", []):
                v, k = m["value"], m["kind"]
                if k == "emocao":
                    pesos = {n: int(x) for n, x in re.findall(r"([^;]+?) (\d{1,3})%", v) if n.strip() in EMOCOES} or ({v: 100} if v in EMOCOES else None)
                    if not pesos:
                        continue
                    v = pesos
                elif k in ("pausa", "volume", "tom"):
                    n = re.search(r"-?\d+(?:[.,]\d+)?", str(v))
                    if not n:
                        continue
                    v = float(n[0].replace(",", "."))
                marcas.append({"tipo": k, "valor": v, "de": m["from"], "ate": m["to"]})
            falas.append({"id": s["id"], "texto": s["text"], "vozes": s["voices"], "inicio": s["start"], "fim": s["end"], "marcas": marcas})
        novo = {"titulo": d.get("title") or "Roteiro", "perfil": perfil if perfil in PERFIS else "Personalizado", "automatica": bool(d.get("automatic")), "aprender": False,
                "vozes": [{"id": v["id"], "nome": v["name"], "fonte": ""} for v in d.get("voices", [])], "falas": falas}
        try:
            return validar(novo)
        except (ValueError, AttributeError, TypeError):
            return None

    def abrir(self, i):
        p = self._arq(i)
        if not p.is_file():
            raise ValueError("Este roteiro não existe mais.")
        return {"id": i, "projeto": json.loads(p.read_text(encoding="utf-8"))}

    def salvar(self, d):
        p = validar(d.get("projeto"))
        i = d.get("id") or secrets.token_hex(8)
        with self.trava:
            self._gravar(self._arq(i), p)
        return {"id": i}

    def apagar(self, i):
        """Vai para uma pasta de apagados; as falas geradas e os sons importados ficam onde estão."""
        p = self._arq(i)
        if p.is_file():
            (self.pasta / "apagados").mkdir(exist_ok=True)
            os.replace(p, self.pasta / "apagados" / p.name)
        return {"ok": True}

    # ------------------------------------------------------- gosto da pessoa
    def gosto(self):
        try:
            return json.loads((self.pasta / "gosto.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def aprender(self, d):
        """Só com a chave ligada: conta qual emoção a pessoa escolhe para cada tipo de frase, por perfil."""
        perfil, emo = d.get("perfil"), d.get("emocao")
        if perfil not in PERFIS or emo not in EMOCOES:
            raise ValueError("Escolha inválida.")
        with self.trava:
            g = self.gosto()
            v = g.setdefault(perfil, {}).setdefault(situacao(_txt(d.get("texto"), 3000), bool(d.get("ultima"))), {})
            v[emo] = min(99, v.get(emo, 0) + 1)
            self._gravar(self.pasta / "gosto.json", g)
        return {"gosto": g}

    # --------------------------------------------------------------- fala
    def _uma(self, p, f, v, gosto):
        """Uma fala numa voz. Texto, voz e ajustes iguais usam o arquivo já pronto."""
        import soundfile as sf
        if not v.get("fonte"):
            raise ValueError("Escolha a voz de " + v["id"] + " · " + v["nome"] + ".")
        partes = pedacos(f, v, p["perfil"], p.get("automatica", True), f is p["falas"][-1] and len(p["falas"]) > 1, gosto)
        alvo = 0 if f.get("solta") else round(float(f["fim"] - f["inicio"]), 2)      # fala sem tempo marcado sai no ritmo natural
        k = hashlib.sha256(json.dumps([VERSAO, partes, v["fonte"], alvo], ensure_ascii=False).encode()).hexdigest()[:24]
        q = self.bib.gerados / f"fala_{k}.wav"
        if not q.is_file():
            self.motor.falar(partes, v["fonte"], alvo, q)
        i = sf.info(str(q))
        return q, i.frames / i.samplerate

    def ouvir(self, d):
        """Uma frase sozinha, com todas as vozes dela juntas."""
        import numpy as np
        import soundfile as sf
        p = validar(d.get("projeto"))
        f = next((x for x in p["falas"] if x["id"] == d.get("fala")), None)
        if f is None:
            raise ValueError("Escolha uma fala.")
        qs = [self._uma(p, f, v, self.gosto()) for v in p["vozes"] if v["id"] in f["vozes"]]
        if len(qs) == 1:
            return {"url": "/gerados/" + qs[0][0].name, "duracao": qs[0][1]}
        ys = [sf.read(q, dtype="float32")[0] for q, _ in qs]
        x = np.zeros(max(map(len, ys)), np.float32)
        for y in ys:
            x[:len(y)] += y / math.sqrt(len(ys))
        q = self.bib.gerados / ("fala_" + hashlib.sha256("|".join(q.name for q, _ in qs).encode()).hexdigest()[:24] + ".wav")
        sf.write(q, x, TAXA, subtype="PCM_24")
        return {"url": "/gerados/" + q.name, "duracao": len(x) / TAXA}

    def amostra(self, d):
        """Ouvir uma voz antes de escolher."""
        fonte = _txt(d.get("fonte"), 300)
        q = self.bib.gerados / ("fala_" + hashlib.sha256(("amostra|" + fonte).encode()).hexdigest()[:24] + ".wav")
        if not q.is_file():
            ingles = fonte.startswith("piper:en")
            self.motor.falar([{"texto": "Hello. This is how I sound." if ingles else "Olá. É assim que eu falo.", "a": dict(NEUTRO), "pausa": 0}], fonte, 0, q)
        return {"url": "/gerados/" + q.name}

    def gerar(self, d):
        """A locução inteira: um arquivo por voz, já nos tempos do roteiro."""
        p = validar(d.get("projeto"))
        falas = [f for f in p["falas"] if re.search(r"\w", f["texto"])]
        if not falas:
            raise ValueError("Escreva o texto antes de gerar.")
        usadas = [v for v in p["vozes"] if any(v["id"] in f["vozes"] for f in falas)]
        for v in usadas:
            if not v.get("fonte"):
                raise ValueError("Escolha a voz de " + v["id"] + " · " + v["nome"] + ".")
        if max(f["fim"] for f in falas) > LIMITE_S:
            raise ValueError("A montagem aceita até 5 minutos. Divida o roteiro em partes.")
        import fila
        return {"job": fila.enfileirar("Gerar locução", lambda ctx: self._gerar(ctx, {**p, "falas": falas}, usadas))}

    def _gerar(self, ctx, p, usadas):
        import numpy as np
        import soundfile as sf
        gosto, falas = self.gosto(), p["falas"]
        total, n, prontas, tempos, avisos = sum(len(f["vozes"]) for f in falas), 0, [], [], []
        for f in falas:
            maior = 0
            for v in usadas:
                if v["id"] in f["vozes"]:
                    ctx.checar_cancelamento()
                    ctx.progresso(100 * n // (total + 1), f"Gravando a fala {n + 1} de {total}")
                    q, s = self._uma(p, f, v, gosto)
                    prontas.append((f, v, q))
                    maior, n = max(maior, s), n + 1
            tempos.append(maior)
        # fala sem tempo marcado fica com a duração falada e leva as seguintes junto; a marcada só anda se a anterior passou do tempo
        novos, anda = [], 0.0
        for f, s in zip(falas, tempos):
            solta = bool(f.get("solta"))
            ini = max(0.0, f["inicio"] + (anda if solta else max(0.0, anda)))
            fim = ini + s if solta else max(ini + f["fim"] - f["inicio"], ini + s)
            sobra = s - (f["fim"] - f["inicio"])
            if not solta and sobra > .02:
                avisos.append({"id": f["id"], "sobra": round(sobra, 2)})
            anda = fim - f["fim"]
            novos.append((round(ini, 3), round(fim, 3)))
        fim = max(b for _, b in novos)
        if fim > LIMITE_S:
            raise ValueError("Falada, a locução passou de 5 minutos. Divida o roteiro em partes.")
        pistas = []
        for v in usadas:
            x = np.zeros(int(fim * TAXA) + TAXA // 10, np.float32)
            for f, w, q in prontas:
                if w is v:
                    y, _ = sf.read(q, dtype="float32")
                    a = int(novos[falas.index(f)][0] * TAXA)
                    y = y[:len(x) - a]
                    x[a:a + len(y)] += y
            q = self.bib.gerados / ("locucao_" + secrets.token_hex(12) + ".wav")
            sf.write(q, np.clip(x, -1, 1), TAXA, subtype="PCM_24")
            st = q.stat()
            pistas.append({"voz": v["id"], "nome": v["nome"], "url": "/gerados/" + q.name, "duracao_ms": len(x) * 1000 // TAXA, "identidade": f"{st.st_size}:{st.st_mtime_ns}", "ativa": atividade(x)})
        return {"pistas": pistas, "tempos": {f["id"]: t for f, t in zip(falas, novos)}, "avisos": avisos}

    def ativa(self, d):
        import estudio_r53
        x = estudio_r53.ler(self.ffmpeg(), self.bib.arquivo(d.get("url")), TAXA)
        return {"ativa": atividade(x)}

    def entender(self, d):
        return {"entendi": direcao(_txt(d.get("texto"), 300))[2]}

    def mono(self, d):
        """Versão de um canal, para quando a pessoa escolhe Mono na saída."""
        src = self.bib.arquivo(d.get("url"))
        q = self.bib.gerados / "previas_r53" / ("previa_" + hashlib.sha256((src.name + str(src.stat().st_mtime_ns)).encode()).hexdigest()[:16] + ".wav")
        q.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([self.ffmpeg(), "-nostdin", "-v", "error", "-y", "-i", str(src), "-ac", "1", "-c:a", "pcm_f32le", str(q)], capture_output=True, text=True, errors="replace", timeout=300, creationflags=SEM_JANELA)
        if r.returncode:
            raise ValueError("Não consegui preparar a versão mono.")
        return {"url": "/gerados/previas_r53/" + q.name}


def ler_roteiro(texto):
    """Texto solto ou 'Nome: fala' em cada linha vira falas. Devolve [(nome ou '', texto)]."""
    r = []
    for l in re.split(r"\n+", texto.replace("\r", "")):
        l = l.strip()
        if not l:
            continue
        m = re.match(r"^([A-Za-zÀ-ÿ0-9][^:]{0,28}):\s+(.+)$", l)
        r.append((m[1].strip(), m[2]) if m else ("", l))
    return r[:500]


def register(rota, corpo, bib, ffmpeg, request):
    a = Audios(bib, ffmpeg)
    post, longo = ("POST",), 4 << 20
    rota("audios", a.listar)
    rota("audios/vozes", lambda: {"vozes": a.motor.vozes()})
    rota("audios/abrir", lambda: a.abrir(corpo().get("id")), post)
    rota("audios/salvar", lambda: a.salvar(corpo()), post, longo)
    rota("audios/apagar", lambda: a.apagar(corpo().get("id")), post)
    rota("audios/aprender", lambda: a.aprender(corpo()), post)
    rota("audios/ouvir", lambda: a.ouvir(corpo()), post, longo)
    rota("audios/amostra", lambda: a.amostra(corpo()), post)
    rota("audios/gerar", lambda: a.gerar(corpo()), post, longo)
    rota("audios/ativa", lambda: a.ativa(corpo()), post)
    rota("audios/entender", lambda: a.entender(corpo()), post)
    rota("audios/mono", lambda: a.mono(corpo()), post)

    def ler_arquivo():
        import formatos_r53 as FMT
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Escolha um arquivo de texto.")
        return {"falas": ler_roteiro(FMT.texto_da_letra(f.filename, f.stream.read(4 * 1024 * 1024 + 1)))}
    rota("audios/ler-arquivo", ler_arquivo, post, 5 << 20)
    rota("audios/ler-texto", lambda: {"falas": ler_roteiro(_txt(corpo().get("texto"), 200000))}, post, 1 << 20)
    return a
