# -*- coding: utf-8 -*-
"""Instrumentos de cada música: descobre o que toca em cada pista separada e divide a pista
quando dois instrumentos ou duas vozes se revezam nela (violão e guitarra, voz 1 e voz 2).

Só lê as pistas da mineração. As divisões são feitas na hora de ouvir e podem ser refeitas,
por isso não mudam os recibos, os produtos nem os motores que estão por baixo.
"""
import json, re, subprocess, threading, time
from contextlib import closing
from pathlib import Path
import numpy as np
import ouvido_r53 as OUV
import voz_r53 as VOZ
from vozes_r53 import gravar_json, ler_json

VERSAO = 3
NOMES = {"violao": "Violão", "guitarra": "Guitarra", "baixo": "Baixo", "piano": "Piano", "piano_eletrico": "Piano elétrico", "cravo": "Cravo",
         "mallets": "Xilofone e sinos", "orgao": "Órgão", "acordeao": "Acordeão", "gaita": "Gaita", "arcos": "Cordas de arco", "harpa": "Harpa", "coro": "Coro",
         "metais": "Metais", "saxofone": "Saxofone", "flauta": "Flauta", "palhetas": "Clarinete e oboé", "banjo_sitar": "Banjo e sitar",
         "sintetizador": "Sintetizador", "bateria": "Percussão"}
FIXAS = {"vocals": "Voz", "drums": "Bateria", "bass": "Baixo"}
# O separador já fez a primeira triagem; aqui só entram as famílias que cabem em cada pista.
CABE = {"guitar": ("violao", "guitarra", "banjo_sitar"),
        "piano": ("piano", "piano_eletrico", "orgao", "cravo", "sintetizador", "mallets", "harpa"),
        "other": tuple(k for k in NOMES if k not in ("baixo", "bateria", "piano", "violao", "guitarra"))}
GERAL = {"guitar": "Violão ou guitarra", "piano": "Teclas", "other": "Outros sons"}
NOMEAR = {"guitar": .40, "piano": .40, "other": .50}      # certeza média abaixo disso não ganha nome: a tela mostra o nome geral
MINIMO, CERTEZA, TROCA = 6.0, 0.45, 3       # segundos de presença, nota mínima e janelas de suavização
ROTA = re.compile(r"^/api/r53/instrumento/([0-9a-f]{64})/([a-z]+)-([a-z0-9_]+)\.wav$")


def _suave(p, n=TROCA):
    """Média móvel que não mistura começo com fim."""
    if len(p) < 2:
        return p
    k = np.ones(2 * n + 1)
    peso = np.convolve(np.ones(len(p)), k, "same")
    return np.stack([np.convolve(p[:, i], k, "same") / peso for i in range(p.shape[1])], 1)


def dividir(notas, classes, vol, rotulo, passo=OUV.JANELA):
    """Notas por janela -> lista de instrumentos {classe, certeza, segundos, trechos}."""
    cabe = [i for i, c in enumerate(classes) if c in CABE[rotulo]]
    toca = vol > max(-55.0, float(vol.max(initial=-180)) - 38)
    if not toca.any() or not cabe:
        return []
    p = notas[:, cabe] * toca[:, None]
    p = _suave(p) / np.maximum(_suave(toca[:, None].astype(float)), 1e-6) * toca[:, None]
    quem = p.argmax(1)
    vivos = []
    for j in range(len(cabe)):
        meu = toca & (quem == j) & (p[:, j] >= CERTEZA)
        if meu.sum() * passo >= max(MINIMO, .06 * toca.sum() * passo):
            vivos.append(j)
    if not vivos:
        return []
    quem = np.array(vivos)[p[:, vivos].argmax(1)]
    soa = np.flatnonzero(toca)             # troca de menos de 3 segundos é dúvida do ouvido, não troca de instrumento
    a = 0
    while a < len(soa):
        b = a
        while b < len(soa) and quem[soa[b]] == quem[soa[a]]:
            b += 1
        if b - a < 4 and (a or b < len(soa)):
            quem[soa[a:b]] = quem[soa[a - 1]] if a else quem[soa[b]]
        a = b
    vivos = [j for j in vivos if (toca & (quem == j)).any()]
    saida = []
    for j in vivos:
        meu = toca & (quem == j)
        # o silêncio entre duas notas do mesmo instrumento continua sendo dele
        trechos, ini, ult = [], None, None
        for i in np.flatnonzero(toca):
            if meu[i]:
                ini = i if ini is None else ini
                ult = i
            elif ini is not None:
                trechos.append([ini, ult + 1])
                ini = None
        if ini is not None:
            trechos.append([ini, ult + 1])
        if trechos:
            saida.append({"classe": classes[cabe[j]], "certeza": round(float(np.mean(p[meu, j])), 2), "segundos": round(float(meu.sum() * passo), 1),
                          "trechos": [[round(a * passo, 2), round(b * passo, 2)] for a, b in trechos]})
    return sorted((x for x in saida if x["certeza"] >= NOMEAR[rotulo]), key=lambda x: -x["segundos"])


class Instrumentos:
    def __init__(self, bib):
        self.b, self.trava, self.fila, self.obra = bib, threading.RLock(), [], None
        self.cache = bib.gerados / "previas_r53" / "instrumentos"
        self.memoria = bib.dados / "ouvido_r53.json"
        self.erros = {}

    # ---------------------------------------------------------------- leitura
    def _job(self, sha):
        pipe = self.b.app.extensions.get("r15_pipeline")
        j = pipe.status()["jobs"].get(sha) if pipe else None
        if not j or j.get("state") not in ("awaiting_validation", "archived"):
            raise ValueError("Esta música ainda não terminou a separação.")
        return j

    def _chave(self, sha, j):
        n = self._quantas(sha)
        return "instr|%d|%s|%s%s" % (VERSAO, sha, "".join(p["sha256"][:12] for p in j.get("products") or []), "|vozes%d" % n if n else "")

    def _quantas(self, sha):
        """Quantas vozes a pessoa disse que a música tem; 0 = o ORFEU decide."""
        return int(((ler_json(self.memoria, {}).get("vozes") or {}).get(sha) or {}).get("quantas") or 0)

    def _corte(self):
        """As correções da pessoa deixam o ORFEU um pouco mais ou menos exigente, sem decidir sozinhas."""
        v = (ler_json(self.memoria, {}).get("vozes") or {}).values()
        return float(np.clip(.7 + .03 * sum(np.sign(d["achei"] - d["quantas"]) for d in v if d.get("quantas") and d.get("achei")), .55, .85))

    def _guardado(self, chave):
        with closing(self.b._ondas()) as c:
            r = c.execute("SELECT dados FROM ondas WHERE chave=?", (chave,)).fetchone()
        return json.loads(r[0]) if r else None

    def ver(self, sha):
        """Resultado pronto, ou pede para o ouvido trabalhar e avisa que está ouvindo."""
        j = self._job(sha)
        chave = self._chave(sha, j)
        r = self._guardado(chave)
        if r:
            return {"estado": "pronto", "pistas": self._pistas(sha, j, r), "nomes": NOMES}
        if chave in self.erros:
            return {"estado": "erro", "erro": self.erros[chave], "pistas": []}
        with self.trava:
            if sha not in self.fila:
                self.fila.append(sha)
            if not (self.obra and self.obra.is_alive()):
                self.obra = threading.Thread(target=self._trabalhar, name="ouvido-r53", daemon=True)
                self.obra.start()
        return {"estado": "ouvindo", "pistas": []}

    def _trabalhar(self):
        while True:
            with self.trava:
                if not self.fila:
                    self.obra = None
                    return
                sha = self.fila[-1]        # a última música aberta é a que a pessoa está vendo
            chave = None
            try:
                j = self._job(sha)
                chave = self._chave(sha, j)
                if not self._guardado(chave):
                    dados = self.ouvir(j, self._quantas(sha))
                    with closing(self.b._ondas()) as c, c:
                        c.execute("INSERT OR REPLACE INTO ondas VALUES(?,?)", (chave, json.dumps(dados)))
            except Exception as e:         # uma pista ruim não pode parar as outras músicas
                self.erros[chave or sha] = (str(e) if isinstance(e, ValueError) else "Não consegui ouvir as pistas: " + type(e).__name__)[:200]
            with self.trava:
                if sha in self.fila:
                    self.fila.remove(sha)

    def _som(self, url):
        r = subprocess.run([self.b.ffmpeg(), "-nostdin", "-v", "error", "-i", str(self.b.arquivo(url)), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(OUV.TAXA), "-f", "f32le", "-"],
                           capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        x = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], "<f4")
        if not len(x):
            raise ValueError("Não encontrei som em uma das pistas.")
        return x

    def _notas(self, x):
        e, c, vol = OUV.escutar(x)
        k, p = OUV.classes(), OUV.instrumentos(e, c)
        ex = [y for y in ler_json(self.memoria, {}).get("exemplos") or [] if y.get("modelo") == VERSAO]   # retrato de outra versão não se compara
        if ex:                             # o que a pessoa já corrigiu pesa, mas não decide sozinho
            v = OUV.resumo(e, c)
            for y in ex:
                if y["classe"] in k:
                    peso = .3 * np.clip((v @ np.array(y["vetor"], np.float32) - .8) / .15, 0, 1)
                    p[:, k.index(y["classe"])] += peso
                    if y.get("era") in k:
                        p[:, k.index(y["era"])] -= peso
        return e, c, vol, np.clip(p, 0, 1)

    def corrigir(self, d):
        """A pessoa diz qual é o instrumento: muda o nome aqui e vira exemplo para as próximas músicas."""
        sha, rotulo, era, nova = str(d["sha"]), str(d["rotulo"]), d.get("classe") or "", str(d["nova"])
        if nova not in NOMES or rotulo not in CABE:
            raise ValueError("Escolha um instrumento da lista.")
        j = self._job(sha)
        r = self._guardado(self._chave(sha, j))
        p = next((p for p in j.get("products") or [] if p["label"] == rotulo), None)
        if not r or not p:
            raise ValueError("Espere o ORFEU terminar de ouvir esta música.")
        a = next((a for a in r[rotulo]["achados"] if a["classe"] == era), None)
        e, c, vol, _ = self._notas(self._som(p["url"]))
        t = np.arange(len(vol)) * OUV.JANELA
        meu = vol > -50
        if a:
            meu &= np.any([(t >= i - .01) & (t < f - .01) for i, f in a["trechos"]], axis=0)
        with self.trava:
            m = ler_json(self.memoria, {})
            m.setdefault("nomes", {}).setdefault(sha, {}).setdefault(rotulo, {})[era] = nova
            if meu.any():
                v = OUV.resumo(e[meu], c[meu]).mean(0)
                v = v / (np.linalg.norm(v) + 1e-9)
                ex = [y for y in m.get("exemplos") or [] if y.get("origem") != [sha, rotulo, era]]
                m["exemplos"] = (ex + [{"modelo": VERSAO, "classe": nova, "era": era if era != nova else "", "origem": [sha, rotulo, era], "vetor": [round(float(q), 4) for q in v]}])[-300:]
            gravar_json(self.memoria, m)
        return self.ver(sha)

    def corrigir_voz(self, d):
        """A pessoa diz quantas vozes a música tem, ou dá um nome a uma delas."""
        sha = str(d["sha"])
        j = self._job(sha)
        r = self._guardado(self._chave(sha, j))
        if not r or "vocals" not in r:
            raise ValueError("Espere o ORFEU terminar de ouvir esta música.")
        with self.trava:
            m = ler_json(self.memoria, {})
            if "quantas" in d:
                n = int(d["quantas"])
                if not 0 <= n <= 4:
                    raise ValueError("Escolha de 1 a 4 vozes.")
                v = m.setdefault("vozes", {}).setdefault(sha, {})
                if not v.get("quantas"):
                    v["achei"] = max(1, len(r["vocals"]["achados"]))
                if n != v.get("quantas", 0):       # a divisão muda, e os nomes antigos perdem o dono
                    m.setdefault("nomes", {}).get(sha, {}).pop("vocals", None)
                v["quantas"] = n
            else:
                nome = re.sub(r"\s+", " ", str(d.get("nome") or "")).strip()[:40]
                n = m.setdefault("nomes", {}).setdefault(sha, {}).setdefault("vocals", {})
                n[str(d.get("classe") or "")] = nome
                if not nome:
                    n.pop(str(d.get("classe") or ""))
            gravar_json(self.memoria, m)
        return self.ver(sha)

    @staticmethod
    def _padroes(achados, tabela, passos, nomes):
        """O que o MCRF confirma de diferente entre as partes de uma pista. Descreve a divisão; não é prova dela,
        porque as partes já foram escolhidas pelo som."""
        from mcrf import familias as F, ondas
        from mcrf.acaso import bh, rng
        meio = passos.mean(1)
        dono = np.array([next((nomes[a["classe"]] for a in achados if any(i <= m < f for i, f in a["trechos"])), "") for m in meio], object)
        t = F.f4_subgrupos([{"nome": "parte", "valores": dono}], [{"nome": k, "valores": v} for k, v in tabela.items()], 199, rng(0)) if len(set(dono) - {""}) > 1 else []
        saida = []
        for q, x in sorted(zip(bh([x["p"] for x in t]) if t else [], t), key=lambda y: -y[1]["estat"]):
            if q <= .05:
                g = x["grafico"]
                alto, baixo = (g["rotulos"][int(np.argmax(g["valores"]))], g["rotulos"][int(np.argmin(g["valores"]))])
                saida.append("%s: maior em %s, menor em %s" % (ondas.MEDIDAS[x["colunas"][1]], alto, baixo))
        return saida[:4]

    def _vozes(self, x, quantas):
        from mcrf import ondas
        v = VOZ.vozes(x, self._corte(), quantas=quantas)
        if len(v) < 2:
            return [], []
        achados = [{"classe": "voz%d" % (i + 1), **{k: a[k] for k in ("certeza", "segundos", "trechos")}} for i, a in enumerate(v)]
        passos = np.array([[i, min(i + 1.6, f)] for a in achados for i0, f in a["trechos"] for i in np.arange(i0, max(i0 + .1, f - .8), 1.6)])
        return achados, self._padroes(achados, ondas.tabela(x, passos), passos, {a["classe"]: "Voz " + a["classe"][3:] for a in achados})

    def ouvir(self, j, quantas=0):
        saida, topo = {}, -180.0
        for p in j.get("products") or []:
            x = self._som(p["url"])
            padroes = []
            if p["label"] in CABE:
                e, _, vol, notas = self._notas(x)
                achados = dividir(notas, OUV.classes(), vol, p["label"])
                if len(achados) > 1:
                    from mcrf import ondas
                    n = len(ondas.MEDIDAS)
                    fino = np.where(e[:, 1024 + n:] > 0, np.nan, e[:, 1024:1024 + n])
                    padroes = self._padroes(achados, {k: fino[:, i] for i, k in enumerate(ondas.MEDIDAS)},
                                            np.array([[i * OUV.JANELA, (i + 1) * OUV.JANELA] for i in range(len(vol))]), NOMES)
            else:
                n = max(1, len(x) // 15360)
                vol = np.array([20 * np.log10(np.sqrt(np.mean(np.square(q))) + 1e-9) for q in np.array_split(x, n)])
                achados = []
                if p["label"] == "vocals":
                    achados, padroes = self._vozes(x, quantas)
            forte = float(np.percentile(vol, 95))
            topo = max(topo, forte)
            saida[p["label"]] = {"achados": achados, "padroes": padroes, "forte": round(forte, 1), "ativo": round(float(np.mean(vol > -50)), 3)}
        for d in saida.values():           # quase nada nesta pista: o instrumento não está na música
            d["vazia"] = d["ativo"] < .04 or d["forte"] < topo - 34
        return saida

    # ---------------------------------------------------------------- pistas
    def _pistas(self, sha, j, r):
        cheias, vazias = [], []
        ditos = (ler_json(self.memoria, {}).get("nomes") or {}).get(sha, {})
        for p in j.get("products") or []:
            rot = p["label"]
            d, dito = r.get(rot) or {"achados": [], "vazia": False}, ditos.get(rot, {})
            base = {"rotulo": rot, "url": p["url"], "sha256": p["sha256"], "de": p["url"], "corrige": rot in CABE, "voz": rot == "vocals", "padroes": d.get("padroes") or []}
            geral = FIXAS.get(rot) or GERAL[rot]
            nomes = {a["classe"]: dito.get(a["classe"], a["classe"]) for a in d["achados"]}
            if d["vazia"]:
                vazias.append({**base, "nome": geral, "vazia": True, "corrige": False})
            elif rot == "vocals" and len(d["achados"]) > 1:
                for i, a in enumerate(d["achados"]):
                    cheias.append({**base, "nome": dito.get(a["classe"]) or "Voz %d" % (i + 1), "classe": a["classe"], "certeza": a["certeza"], "dividida": True,
                                   "segundos": a["segundos"], "trechos": a["trechos"], "vozes": len(d["achados"]),
                                   "url": "/api/r53/instrumento/%s/%s-%s.wav?v=%d" % (sha, rot, a["classe"], self._quantas(sha))})
            elif rot == "vocals":
                cheias.append({**base, "nome": dito.get("") or geral, "classe": "", "vozes": 1})
            elif rot in FIXAS or not d["achados"]:
                cheias.append({**base, "nome": NOMES.get(dito.get(""), geral), "classe": "", "incerta": rot not in FIXAS and "" not in dito})
            elif len(set(nomes.values())) == 1:      # um só instrumento: a pista inteira é dele
                a = d["achados"][0]
                cheias.append({**base, "nome": NOMES[nomes[a["classe"]]], "classe": a["classe"], "certeza": a["certeza"]})
            else:
                for a in d["achados"]:
                    cheias.append({**base, "nome": NOMES[nomes[a["classe"]]], "classe": a["classe"], "certeza": a["certeza"], "dividida": True, "segundos": a["segundos"],
                                   "trechos": a["trechos"], "url": "/api/r53/instrumento/%s/%s-%s.wav" % (sha, rot, a["classe"])})
        return cheias + vazias

    def _parte(self, url):
        m = ROTA.match(str(url).split("?")[0])
        if not m:
            raise ValueError("Endereço inválido.")
        sha, rotulo, classe = m.groups()
        j = self._job(sha)
        r = self._guardado(self._chave(sha, j)) or {}
        a = next((a for a in (r.get(rotulo) or {}).get("achados", []) if a["classe"] == classe), None)
        p = next((p for p in j.get("products") or [] if p["label"] == rotulo), None)
        if not a or not p:
            raise ValueError("Esta divisão não existe mais. Abra a música de novo.")
        return p, a

    def arquivo(self, url):
        """Escreve a pista só com os trechos do instrumento; o resto vira silêncio, no mesmo tempo da música."""
        import soundfile as sf
        p, a = self._parte(url)
        self.cache.mkdir(parents=True, exist_ok=True)
        destino = self.cache / ("%s-%s-%d-%d.wav" % (p["sha256"][:24], a["classe"], VERSAO, self._quantas(ROTA.match(str(url).split("?")[0]).group(1))))
        with self.trava:
            if destino.is_file():
                destino.touch()
                return destino
            novo = destino.with_suffix(".tmp")
            with sf.SoundFile(self.b.arquivo(p["url"])) as f, sf.SoundFile(novo, "w", f.samplerate, f.channels, "PCM_16", format="WAV") as g:
                sr, pos = f.samplerate, 0
                rampa = .03
                pontos_t, pontos_v = [-1.0], [0.0]
                for ini, fim in a["trechos"]:
                    pontos_t += [max(0, ini - rampa), max(0, ini - rampa) + rampa, fim, fim + rampa]
                    pontos_v += [0, 1, 1, 0]
                if a["trechos"][0][0] == 0:
                    pontos_v[1] = 1
                for bloco in f.blocks(1 << 18, dtype="float32", always_2d=True):
                    t = (pos + np.arange(len(bloco))) / sr
                    g.write(bloco * np.interp(t, pontos_t, pontos_v)[:, None].astype("float32"))
                    pos += len(bloco)
            novo.replace(destino)
            velhos = sorted(self.cache.glob("*.wav"), key=lambda q: q.stat().st_mtime)[:-24]
            for v in velhos:               # guarda só as últimas ouvidas: não enche o disco
                try:
                    v.unlink()
                except OSError:
                    pass
            return destino

    def onda(self, url, n):
        """Desenho da divisão tirado da pista inteira, sem escrever arquivo."""
        p, a = self._parte(url)
        o = self.b.onda(p["url"], n)
        d = o["duracao"]
        dentro = [any(i / n * d < fim and (i + 1) / n * d > ini for ini, fim in a["trechos"]) for i in range(n)]
        v = [x if k else 0 for x, k in zip(o["picos"], dentro)]
        m = max(v) or 1
        return {"duracao": d, "picos": [round(x / m, 3) for x in v]}
