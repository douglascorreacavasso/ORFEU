# -*- coding: utf-8 -*-
"""Mesa de música: guarda a composição e faz as edições locais que faltavam nas telas.

Tudo aqui trabalha sobre cópias. A composição nova continua no motor de música
que já existia; estas rotas cuidam de projeto, letra no tempo, palavra e duração.
"""
import hashlib
import json
import math
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path

from vozes_r53 import gravar_json, ler_json

SR = 44100
IDENT = re.compile(r"^m-[0-9a-f]{16}$")
SEMITONS = 7


def _pcm(ff, p, taxa=SR):
    import numpy as np
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", str(p), "-map", "0:a:0", "-vn", "-ac", "2", "-ar", str(taxa), "-f", "f32le", "-"],
                       capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], dtype="<f4").reshape(-1, 2).copy()
    if not len(x):
        raise ValueError("Não encontrei som neste arquivo.")
    return x


def _filtro(ff, x, af):
    import numpy as np
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", af, "-f", "f32le", "-"],
                       input=x.astype("<f4").tobytes(), capture_output=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError("O ajuste de áudio falhou.")
    return np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], dtype="<f4").reshape(-1, 2).copy()


def _ajustar(x, n):
    import numpy as np
    return x[:n] if len(x) >= n else np.pad(x, ((0, n - len(x)), (0, 0)))


def _colar(antes, meio, depois, ref_ini, ref_fim, fade=0.012):
    """Junta as partes; a passagem usa só amostras de dentro do trecho editado."""
    import numpy as np
    meio = meio.copy()
    n = min(int(fade * SR), len(meio) // 3, len(ref_ini), len(ref_fim))
    if n > 1:
        r = np.linspace(0, 1, n, dtype=np.float32)[:, None]
        meio[:n] = ref_ini[:n] * (1 - r) + meio[:n] * r
        meio[-n:] = meio[-n:] * (1 - r) + ref_fim[-n:] * r
    return np.concatenate([antes, meio, depois])


def _intervalo(a, b, dur, minimo, maximo):
    a, b = float(a), float(b)
    if not (math.isfinite(a) and math.isfinite(b)) or a < 0 or b > dur + 0.05 or not minimo <= b - a <= maximo:
        raise ValueError("Escolha um trecho entre %s e %s segundos, dentro da música." % (str(minimo).replace(".", ","), int(maximo)))
    return int(a * SR), int(min(b, dur) * SR)


def editar_palavra(x, a, b, segundos, semitons, curva, ff):
    import numpy as np
    lo, hi = _intervalo(a, b, len(x) / SR, 0.08, 15)
    parte = x[lo:hi]
    velho, novo = len(parte) / SR, float(segundos)
    if not math.isfinite(novo) or not 0.5 <= novo / velho <= 3:
        raise ValueError("A duração nova precisa ficar entre metade e o triplo da original.")
    semitons = float(semitons)
    if not math.isfinite(semitons) or abs(semitons) > SEMITONS:
        raise ValueError("O tom vai de -7 a +7 semitons.")
    n = int(round(novo * SR))
    if abs(novo / velho - 1) > 1e-4 or semitons:
        parte = _filtro(ff, parte, "rubberband=tempo=%.8f:pitch=%.8f:formant=preserved:window=short:transients=smooth" % (velho / novo, 2 ** (semitons / 12)))
    parte = _ajustar(parte, n)
    pts = [(float(p[0]), float(p[1])) for p in curva or []]
    if pts:
        if len(pts) > 16 or any(not (0 <= p <= 1 and 0 <= v <= 1) for p, v in pts):
            raise ValueError("Curva de intensidade inválida.")
        pts.sort()
        g = np.interp(np.linspace(0, 1, n), [p for p, _ in pts], [v for _, v in pts]).astype(np.float32)
        parte = parte * g[:, None]
        # a palavra seguinte volta ao volume normal sem estalo
        volta = min(int(0.012 * SR), n // 4)
        fim = x[hi - volta:hi]
        r = np.linspace(0, 1, volta, dtype=np.float32)[:, None]
        parte[:volta] = x[lo:lo + volta] * (1 - r) + parte[:volta] * r
        parte[-volta:] = parte[-volta:] * (1 - r) + fim * r
        return np.concatenate([x[:lo], parte, x[hi:]])
    return _colar(x[:lo], parte, x[hi:], x[lo:hi], x[lo:hi])


def ampliar(x, a, b, acrescentar, bpm=None, compasso=4):
    """Repete o próprio trecho, em compassos inteiros quando o BPM é conhecido. Não muda o andamento."""
    import numpy as np
    lo, hi = _intervalo(a, b, len(x) / SR, 1, 300)
    extra = float(acrescentar)
    if not math.isfinite(extra) or not 1 <= extra <= 180:
        raise ValueError("Acrescente de 1 a 180 segundos.")
    volta = hi - lo
    if bpm:
        bpm = float(bpm)
        if not 30 <= bpm <= 300:
            raise ValueError("Andamento inválido.")
        comp = compasso * 60 / bpm
        if comp * SR <= volta:
            volta = int(int(volta / SR / comp) * comp * SR)
            extra = max(1, round(extra / comp)) * comp
    trecho = x[hi - volta:hi]
    alvo = int(extra * SR)
    n = min(int(0.04 * SR), volta // 4)
    # cada volta começa e termina no mesmo ponto do compasso; só a passagem é misturada
    rampa = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    cont = x[hi:hi + n]
    volta_nova = trecho.copy()
    if len(cont) == n:
        volta_nova[:n] = cont * (1 - rampa) + volta_nova[:n] * rampa
    else:                                   # o trecho vai até o fim da música
        volta_nova[:n] *= rampa
    total = volta * math.ceil(alvo / volta)
    novo = np.tile(volta_nova, (total // volta, 1))[:alvo]
    # última emenda: o fim da extensão entrega para a música que segue
    m = min(n, len(x) - hi, len(novo))
    if m > 1 and total != alvo:
        antes = x[hi - m:hi]
        novo[-m:] = novo[-m:] * (1 - rampa[:m]) + antes * rampa[:m]
    return np.concatenate([x[:hi], novo, x[hi:]]), len(novo) / SR


def esticar(x, a, b, acrescentar, ff):
    """Deixa o próprio trecho mais lento, sem mudar o tom, até ocupar o tempo pedido."""
    lo, hi = _intervalo(a, b, len(x) / SR, 1, 600)
    velho = (hi - lo) / SR
    novo = velho + float(acrescentar)
    if not math.isfinite(novo) or not 1 <= novo / velho <= 2:
        raise ValueError("Sem manter o andamento, o trecho pode ficar no máximo com o dobro do tempo.")
    parte = _ajustar(_filtro(ff, x[lo:hi], "rubberband=tempo=%.8f:formant=preserved:transients=smooth" % (velho / novo)), int(round(novo * SR)))
    return _colar(x[:lo], parte, x[hi:], x[lo:hi], x[lo:hi]), novo - velho


class Musica:
    def __init__(self, bib, ffmpeg):
        self.bib, self.ffmpeg = bib, ffmpeg
        self.arq = bib.dados / "musicas_r53.json"
        self.sinc = bib.dados / "letra_no_tempo_r53.json"
        self.previas = bib.gerados / "previas_r53"
        self.trava = threading.RLock()

    # ---------------------------------------------------------- composição
    def listar(self):
        d = ler_json(self.arq, {})
        return [{"id": i, "titulo": p.get("titulo"), "estilo": p.get("estilo"), "capa": p.get("capa"), "quando": p.get("quando", 0),
                 "versoes": len(p.get("versoes") or [])} for i, p in sorted(d.items(), key=lambda x: -x[1].get("quando", 0)) if not p.get("lixeira")]

    def abrir(self, i):
        p = ler_json(self.arq, {}).get(i)
        if not p:
            raise ValueError("Composição não encontrada.")
        return p

    def salvar(self, p):
        if not isinstance(p, dict) or not isinstance(p.get("titulo"), str) or not 1 <= len(p["titulo"].strip()) <= 120:
            raise ValueError("Dê um nome para a música.")
        if len(json.dumps(p, ensure_ascii=False)) > 600_000:
            raise ValueError("Esta composição ficou grande demais.")
        i = p.get("id") or "m-" + secrets.token_hex(8)
        if not IDENT.match(str(i)):
            raise ValueError("Composição inválida.")
        for v in p.get("versoes") or []:
            if v.get("url"):
                try:
                    self.bib.arquivo(v["url"])
                except ValueError:
                    v["ausente"] = True
        p.update(id=i, quando=time.time())
        with self.trava:
            d = ler_json(self.arq, {})
            d[i] = p
            gravar_json(self.arq, d)
        return {"id": i, "quando": p["quando"]}

    # ---------------------------------------------------------- áudio
    def _fonte(self, d):
        return self.bib.arquivo(d.get("url"))

    def _guardar(self, x, previa, nome, letra=None):
        import numpy as np
        import soundfile as sf
        if not np.isfinite(x).all():
            raise ValueError("O resultado ficou com amostras inválidas.")
        pasta = self.previas if previa else self.bib.gerados
        pasta.mkdir(parents=True, exist_ok=True)
        p = pasta / (("previa_" if previa else "versao_") + secrets.token_hex(8) + ".wav")
        sf.write(p, x, SR, subtype="PCM_24")
        if previa:
            velhas = sorted(pasta.glob("previa_*.wav"), key=lambda q: q.stat().st_mtime)[:-40]
            for q in velhas:
                q.unlink(missing_ok=True)
            return "/gerados/previas_r53/" + p.name
        import biblioteca as BIB
        url = "/gerados/" + p.name
        BIB.add_som(str(nome or "Versão editada")[:120], url, tags=["musica", "edicao"], tipo="musica", source_metadata={"letra": str(letra or "")[:20000]})
        return url

    def palavra(self, d):
        ff = self.ffmpeg()
        x = _pcm(ff, self._fonte(d))
        a, b = float(d["inicio"]), float(d["fim"])
        y = editar_palavra(x, a, b, d.get("segundos", b - a), d.get("semitons", 0), d.get("curva"), ff)
        muda = (len(y) - len(x)) / SR
        if d.get("previa"):
            m = int(max(0, a - 1) * SR), int((b + 1) * SR)
            return {"url": self._guardar(y[m[0]:m[1] + int(muda * SR)], True, ""), "antes": self._guardar(x[m[0]:m[1]], True, ""), "muda": muda}
        return {"url": self._guardar(y, False, d.get("nome"), d.get("letra")), "muda": muda, "duracao": len(y) / SR}

    def ampliar(self, d):
        x = _pcm(self.ffmpeg(), self._fonte(d))
        if d.get("andamento") is False:
            y, extra = esticar(x, d["inicio"], d["fim"], d["acrescentar"], self.ffmpeg())
        else:
            y, extra = ampliar(x, d["inicio"], d["fim"], d["acrescentar"], d.get("bpm") or None, int(d.get("compasso") or 4))
        if d.get("deslocar") is False:      # o que vem depois não anda: o trecho novo ocupa o lugar dele
            import numpy as np
            fim = int(float(d["fim"]) * SR) + int(extra * SR)
            if fim >= len(x):
                raise ValueError("Não há música suficiente depois deste trecho. Deixe as seções seguintes andarem.")
            y = _colar(y[:fim - SR // 4], y[fim - SR // 4:fim], x[fim:], y[fim - SR // 4:fim], x[fim - SR // 4:fim])
            y = np.ascontiguousarray(y)
        if d.get("previa"):
            fim = int(float(d["fim"]) * SR)
            junta = fim + int(extra * SR)
            import numpy as np
            t = 4 * SR
            if junta - fim <= 2 * t:
                z = y[max(0, fim - t):junta + t]
            else:       # as duas emendas, uma depois da outra
                z = np.concatenate([y[max(0, fim - t):fim + t], np.zeros((SR // 3, 2), np.float32), y[junta - t:junta + t]])
            return {"url": self._guardar(z, True, ""), "acrescentou": extra}
        return {"url": self._guardar(y, False, d.get("nome"), d.get("letra")), "acrescentou": extra, "duracao": len(y) / SR}

    def recorte(self, d):
        """Um ou mais recortes, em sequência, num arquivo só: serve de referência para o motor de música."""
        import numpy as np
        ff, partes, total = self.ffmpeg(), [], 0
        for r in (d.get("recortes") or [])[:12]:
            x = _pcm(ff, self.bib.arquivo_de_voz(r.get("url")))
            lo, hi = _intervalo(r.get("inicio", 0), r.get("fim") or min(30, len(x) / SR), len(x) / SR, 1, 300)
            parte = x[lo:min(hi, lo + (60 * SR - total))].copy()
            if len(parte) < SR:
                break
            f = SR // 50
            rampa = np.linspace(0, 1, f, dtype=np.float32)[:, None]
            parte[:f] *= rampa
            parte[-f:] *= rampa[::-1]
            partes.append(parte)
            total += len(parte)
        if not partes:
            raise ValueError("Escolha um recorte de pelo menos um segundo.")
        return {"url": self._guardar(np.concatenate(partes), True, ""), "duracao": total / SR}

    def dueto(self, d):
        """Escuta das duas vozes com as amostras guardadas: uma, a outra e as duas juntas."""
        import numpy as np
        ff, partes = self.ffmpeg(), []
        urls = [u for u in d.get("vozes") or [] if u][:2]
        if not urls:
            raise ValueError("Escolha uma voz com amostra.")
        for u in urls:
            p = self.bib.arquivo_de_voz(u)
            x = _pcm(ff, p)[:5 * SR]
            x = x * min(8, 0.09 / (float(np.sqrt(np.mean(x ** 2))) + 1e-6))
            f = min(SR // 20, len(x) // 4)
            r = np.linspace(0, 1, f, dtype=np.float32)[:, None]
            x[:f] *= r
            x[-f:] *= r[::-1]
            partes.append(x)
        if len(partes) == 2:
            n = max(map(len, partes))
            juntas = sum(_ajustar(p, n) for p in partes) * 0.75
            som = [partes[0], partes[1], juntas] if d.get("distribuicao") != "juntas" else [juntas]
        else:
            som = partes
        return {"url": self._guardar(np.clip(np.concatenate(som), -0.98, 0.98), True, "")}

    # ---------------------------------------------------------- letra no tempo
    def _chave(self, p, letra):
        st = p.stat()
        return hashlib.sha256(("%s|%d|%d|%s" % (p.name, st.st_size, st.st_mtime_ns, letra)).encode()).hexdigest()

    def linhas(self, d):
        """Acha onde cada linha é cantada. Demora na primeira vez; depois fica guardado."""
        p, letra = self._fonte(d), str(d.get("letra") or "").strip()
        if not letra:
            raise ValueError("Esta versão não tem letra.")
        k = self._chave(p, letra)
        pronto = ler_json(self.sinc, {}).get(k)
        if pronto:
            return {"linhas": pronto}
        import fila

        def tarefa(ctx):
            import video_letra as VL
            ctx.progresso(10, "Achando onde a voz canta")
            r = [{"inicio": round(float(a), 3), "fim": round(float(b), 3), "texto": t} for a, b, t in VL.sincronizar(letra, str(p))]
            with self.trava:
                g = ler_json(self.sinc, {})
                g[k] = r
                gravar_json(self.sinc, dict(list(g.items())[-300:]))
            return {"linhas": r}
        return {"job": fila.enfileirar("Letra no tempo", tarefa)}


def register(rota, corpo, bib, ffmpeg):
    m = Musica(bib, ffmpeg)
    from flask import request
    post = ("POST",)
    rota("musicas", lambda: {"itens": m.listar(), "csrf": bib.csrf})
    rota("musica", lambda: {"projeto": m.abrir(request.args.get("id"))})
    rota("musica", lambda: m.salvar(corpo().get("projeto")), post, 1 << 20)
    rota("musica/linhas", lambda: m.linhas(corpo()), post)
    rota("musica/palavra", lambda: m.palavra(corpo()), post)
    rota("musica/ampliar", lambda: m.ampliar(corpo()), post)
    rota("musica/recorte", lambda: m.recorte(corpo()), post)
    rota("musica/dueto", lambda: m.dueto(corpo()), post)
    return m
