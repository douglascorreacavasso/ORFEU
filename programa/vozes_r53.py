# -*- coding: utf-8 -*-
"""Pastas de voz: uma voz, uma versão por idioma, arquivos analisados só para ela.

Cada arquivo importado aqui serve apenas para aquela voz. Os instrumentos são
retirados quando o separador local existe; sem ele, a pessoa é avisada e o áudio
é usado como veio. O resultado é um perfil próprio (medidas do timbre + os melhores
trechos), registrado como referência do clonador já existente.
"""
import hashlib
import json
import math
import os
import queue
import re
import secrets
import threading
import time
from pathlib import Path

import formatos_r53 as FMT

IDIOMAS = {"pt": "português", "en": "inglês", "es": "espanhol", "fr": "francês", "it": "italiano", "de": "alemão", "ja": "japonês",
           "ko": "coreano", "zh-cn": "chinês", "ru": "russo", "pl": "polonês", "tr": "turco", "nl": "holandês", "cs": "tcheco",
           "ar": "árabe", "hu": "húngaro", "hi": "hindi"}
TAXA = 24000
ID = re.compile(r"^v-[0-9a-f]{32}$")
SHA = re.compile(r"^[0-9a-f]{64}$")


def gravar_json(caminho, dados):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name("." + caminho.name + "." + secrets.token_hex(4) + ".tmp")
    try:
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, caminho)
    finally:
        if tmp.exists():
            tmp.unlink()


def ler_json(caminho, padrao):
    try:
        v = json.loads(Path(caminho).read_text(encoding="utf-8"))
        return v if isinstance(v, type(padrao)) else padrao
    except FileNotFoundError:
        return padrao


def sha_arquivo(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def medir(y, sr=TAXA):
    """Medidas do timbre: servem para comparar vozes, não provam identidade."""
    import librosa
    import numpy as np
    y = np.asarray(y, dtype=np.float32)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)[1:]
    f0 = librosa.yin(y, fmin=65, fmax=1000, sr=sr, frame_length=2048)
    rms = librosa.feature.rms(y=y, frame_length=2048)[0][:len(f0)]
    forte = f0[:len(rms)][rms > max(1e-4, float(np.percentile(rms, 40)))]
    return {"vetor": [round(float(v), 4) for v in np.concatenate([mfcc.mean(axis=1), mfcc.std(axis=1)])],
            "tom_hz": round(float(np.median(forte)), 1) if len(forte) else None,
            "brilho_hz": round(float(librosa.feature.spectral_centroid(y=y, sr=sr).mean()), 1)}


def semelhanca(a, b):
    """0 a 1; próximo de 1 quer dizer timbre parecido."""
    if not a or not b or len(a) != len(b):
        return 0.0
    d = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / len(a))
    return round(math.exp(-d / 12.0), 3)


def recortar_trechos(y, sr=TAXA, minimo=3.0, maximo=11.0, total=150.0):
    """Trechos com voz, sem estouro e sem silêncio longo, do melhor para o pior."""
    import librosa
    import numpy as np
    partes = librosa.effects.split(y, top_db=34, frame_length=2048, hop_length=512)
    juntos = []
    for a, b in partes:
        if juntos and a - juntos[-1][1] < 0.35 * sr and b - juntos[-1][0] <= maximo * sr:
            juntos[-1][1] = b
        else:
            juntos.append([a, b])
    cand = []
    for a, b in juntos:
        while b - a >= minimo * sr:
            f = min(b, a + int(maximo * sr))
            z = y[a:f]
            pico = float(np.abs(z).max())
            rms = float(np.sqrt(np.mean(z * z)))
            if rms > 0.004:
                estouro = float(np.mean(np.abs(z) > 0.985))
                chato = float(librosa.feature.spectral_flatness(y=z).mean())
                nota = 1.0 - min(1.0, chato * 4) - min(0.6, estouro * 60) + min(0.3, (f - a) / sr / 40) + min(0.2, rms * 1.5)
                cand.append((nota, a, f, pico, rms))
            a = f
    cand.sort(reverse=True)
    saida, soma = [], 0.0
    for nota, a, f, pico, rms in cand:
        if soma >= total:
            break
        saida.append({"inicio": a, "fim": f, "nota": round(nota, 3), "ganho": min(4.0, 0.89 / max(pico, 1e-4))})
        soma += (f - a) / sr
    return saida


class Vozes:
    def __init__(self, raiz, ffmpeg, separador=None, registrar_clone=None):
        self.raiz = Path(raiz)
        self.pasta = self.raiz / "vozes_clonadas" / "vozes_r53"
        self.db = self.raiz / "dados_aprendizado" / "vozes_r53.json"
        self.ffmpeg = ffmpeg
        self.separador = separador
        self.registrar_clone = registrar_clone
        self.trava = threading.RLock()
        self.fila = queue.Queue()
        self.operario = None
        d = self._ler()
        mudou = False
        for i, v in d["vozes"].items():
            for idioma, ver in v["versoes"].items():
                for arq in ver["arquivos"]:
                    if arq["estado"] not in ("pronto", "erro"):   # o programa fechou no meio
                        arq["estado"] = "na fila"
                        mudou = True
                        self.fila.put((i, idioma, arq["id"]))
        if mudou:
            self._gravar(d)
            self._acordar()

    def _ler(self):
        d = ler_json(self.db, {})
        d.setdefault("vozes", {})
        return d

    def _gravar(self, d):
        gravar_json(self.db, d)

    @staticmethod
    def _texto(v, limite, obrigatorio=False):
        v = re.sub(r"[\x00-\x1f\x7f]", "", str(v or "")).strip()[:limite]
        if obrigatorio and not v:
            raise ValueError("Dê um nome para a voz.")
        return v

    def criar(self, nome, tipo="", timbre="", idioma="pt", autorizado=False):
        nome = self._texto(nome, 80, True)
        if autorizado is not True:
            raise ValueError("Confirme que você tem autorização para usar esta voz.")
        with self.trava:
            d = self._ler()
            if any(v["nome"].casefold() == nome.casefold() for v in d["vozes"].values()):
                raise ValueError("Já existe uma voz com esse nome.")
            i = "v-" + secrets.token_hex(16)
            d["vozes"][i] = {"nome": nome, "tipo": self._texto(tipo, 30), "timbre": self._texto(timbre, 30), "autorizado": True,
                             "criada": time.time(), "versoes": {}}
            self._gravar(d)
        self.versao(i, idioma)
        return i

    def versao(self, i, idioma):
        if idioma not in IDIOMAS:
            raise ValueError("Idioma não disponível no clonador.")
        with self.trava:
            d = self._ler()
            d["vozes"][self._id(d, i)]["versoes"].setdefault(idioma, {"arquivos": [], "perfil": None, "criada": time.time()})
            self._gravar(d)

    def editar(self, i, campos):
        with self.trava:
            d = self._ler()
            v = d["vozes"][self._id(d, i)]
            for k, n in (("tipo", 30), ("timbre", 30)):
                if k in campos:
                    v[k] = self._texto(campos[k], n)
            self._gravar(d)

    @staticmethod
    def _id(d, i):
        if not isinstance(i, str) or not ID.match(i) or i not in d["vozes"]:
            raise ValueError("Voz não encontrada.")
        return i

    def achar_por_nome(self, nome):
        return next((i for i, v in self._ler()["vozes"].items() if v["nome"].casefold() == nome.strip().casefold()), None)

    def pasta_versao(self, i, idioma):
        return self.pasta / i / idioma

    def importar(self, i, idioma, caminho, nome, ja_separado=False):
        """Copia o arquivo para a pasta desta voz e agenda a análise só para ela."""
        caminho = Path(caminho)
        if caminho.suffix.lower() in FMT.DOCUMENTOS:
            raise ValueError("Documento de texto não serve para voz; importe áudio ou vídeo.")
        self.versao(i, idioma)
        digest = sha_arquivo(caminho)
        destino = self.pasta_versao(i, idioma) / "originais"
        destino.mkdir(parents=True, exist_ok=True)
        with self.trava:
            d = self._ler()
            arquivos = d["vozes"][i]["versoes"][idioma]["arquivos"]
            if any(a["sha256"] == digest for a in arquivos):
                return None
            alvo = destino / (digest[:16] + (caminho.suffix.lower()[:12] or ".bin"))
            if not alvo.exists():
                import shutil
                shutil.copyfile(caminho, alvo)
            aid = secrets.token_hex(8)
            arquivos.append({"id": aid, "nome": self._texto(nome, 160) or caminho.name, "sha256": digest, "arquivo": alvo.name,
                             "estado": "na fila", "separado": bool(ja_separado), "quando": time.time(), "trechos": []})
            self._gravar(d)
        self.fila.put((i, idioma, aid))
        self._acordar()
        return aid

    def _acordar(self):
        with self.trava:
            if self.operario is None or not self.operario.is_alive():
                self.operario = threading.Thread(target=self._trabalhar, name="orfeu-vozes-r53", daemon=True)
                self.operario.start()

    def _trabalhar(self):
        while True:
            try:
                item = self.fila.get(timeout=20)
            except queue.Empty:
                return
            try:
                self._processar(*item)
            except Exception as e:
                self._marcar(*item, estado="erro", erro=str(e)[:200] or type(e).__name__)

    def _marcar(self, i, idioma, aid, **campos):
        with self.trava:
            d = self._ler()
            v = d["vozes"].get(i)
            a = next((a for a in (v or {"versoes": {}})["versoes"].get(idioma, {"arquivos": []})["arquivos"] if a["id"] == aid), None)
            if a is None:
                return None   # a pessoa apagou enquanto analisava
            a.update(campos)
            self._gravar(d)
            return dict(a)

    def _processar(self, i, idioma, aid):
        import numpy as np
        import soundfile as sf
        a = self._marcar(i, idioma, aid, estado="convertendo", erro=None)
        if a is None:
            return
        pasta = self.pasta_versao(i, idioma)
        fonte = pasta / "originais" / a["arquivo"]
        trabalho = pasta / (".trabalho-" + aid)
        trabalho.mkdir(parents=True, exist_ok=True)
        try:
            separado = a["separado"]
            if not separado and self.separador:
                self._marcar(i, idioma, aid, estado="retirando instrumentos")
                voz = self.separador(fonte, trabalho)
                if voz:
                    fonte, separado = voz, True
            mono = FMT.converter(self.ffmpeg(), fonte, trabalho / "voz.wav", taxa=TAXA, canais=1, limite_s=3600)
            self._marcar(i, idioma, aid, estado="analisando a voz", separado=separado)
            y, _ = sf.read(mono, dtype="float32")
            trechos = []
            (pasta / "trechos").mkdir(exist_ok=True)
            for t in recortar_trechos(y):
                z = np.clip(y[t["inicio"]:t["fim"]] * t["ganho"], -1, 1)
                nome = hashlib.sha256(z.tobytes()).hexdigest()
                alvo = pasta / "trechos" / (nome + ".wav")
                if not alvo.exists():
                    sf.write(alvo, z, TAXA, subtype="PCM_16")
                trechos.append({"sha": nome, "inicio_s": round(t["inicio"] / TAXA, 2), "fim_s": round(t["fim"] / TAXA, 2),
                                "nota": t["nota"], "medidas": medir(z)})
            if not trechos:
                raise ValueError("Não achei fala ou canto claro de pelo menos 3 segundos.")
            with self.trava:   # "pronto" só aparece junto com o perfil
                if self._marcar(i, idioma, aid, estado="pronto", trechos=trechos, duracao_s=round(len(y) / TAXA, 1)):
                    self.refazer_perfil(i, idioma)
        finally:
            import shutil
            shutil.rmtree(trabalho, ignore_errors=True)

    def refazer_perfil(self, i, idioma):
        """Junta todos os arquivos prontos desta versão num perfil só dela."""
        import numpy as np
        with self.trava:
            d = self._ler()
            v = d["vozes"][self._id(d, i)]
            ver = v["versoes"][idioma]
            t = sorted((t for a in ver["arquivos"] if a["estado"] == "pronto" for t in a["trechos"]), key=lambda t: -t["nota"])
            if not t:
                ver["perfil"] = None
            else:
                m = np.array([x["medidas"]["vetor"] for x in t])
                centro = np.median(m, axis=0)
                dist = np.sqrt(((m - centro) ** 2).mean(axis=1))
                limite = float(np.median(dist) * 2.2 + 1e-6)
                bons = [x for x, k in zip(t, dist) if k <= limite] or t   # trecho muito diferente deve ser outra voz
                m = np.array([x["medidas"]["vetor"] for x in bons])
                toms = [x["medidas"]["tom_hz"] for x in bons if x["medidas"]["tom_hz"]]
                seg = sum(x["fim_s"] - x["inicio_s"] for x in bons)
                ver["perfil"] = {"schema": "orfeu-voz-r53/1", "vetor": [round(float(x), 4) for x in m.mean(axis=0)],
                                 "variacao": [round(float(x), 4) for x in m.std(axis=0)],
                                 "tom_hz": round(float(np.median(toms)), 1) if toms else None,
                                 "segundos": round(seg, 1), "trechos": len(bons), "descartados": len(t) - len(bons),
                                 "referencias": [x["sha"] for x in bons[:8]], "atualizado": time.time(), "pesos_treinados": False}
            self._gravar(d)
            perfil = ver["perfil"]
            nome = v["nome"] + " (" + IDIOMAS[idioma] + ")"
            refs = [str(self.pasta_versao(i, idioma) / "trechos" / (s + ".wav")) for s in (perfil or {}).get("referencias", [])]
        gravar_json(self.pasta_versao(i, idioma) / "perfil.json", perfil or {})
        if self.registrar_clone:
            self.registrar_clone(nome, refs)
        return perfil

    def apagar_arquivo(self, i, idioma, aid):
        with self.trava:
            d = self._ler()
            ver = d["vozes"][self._id(d, i)]["versoes"].get(idioma) or {"arquivos": []}
            a = next((a for a in ver["arquivos"] if a["id"] == aid), None)
            if a is None:
                raise ValueError("Arquivo não encontrado.")
            ver["arquivos"].remove(a)
            self._gravar(d)
        em_uso = {t["sha"] for x in ver["arquivos"] for t in x["trechos"]}
        base = self.pasta_versao(i, idioma)
        for p in [base / "originais" / a["arquivo"]] + [base / "trechos" / (t["sha"] + ".wav") for t in a["trechos"] if t["sha"] not in em_uso]:
            p.unlink(missing_ok=True)
        self.refazer_perfil(i, idioma)

    def apagar_de_vez(self, i):
        import shutil
        with self.trava:
            d = self._ler()
            v = d["vozes"].pop(self._id(d, i))
            self._gravar(d)
        if self.registrar_clone:
            for idioma in v["versoes"]:
                self.registrar_clone(v["nome"] + " (" + IDIOMAS[idioma] + ")", [])
        shutil.rmtree(self.pasta / i, ignore_errors=True)

    def trecho(self, i, idioma, sha):
        if not ID.match(str(i)) or idioma not in IDIOMAS or not SHA.match(str(sha)):
            raise ValueError("Trecho inválido.")
        p = self.pasta_versao(i, idioma) / "trechos" / (sha + ".wav")
        if p.is_symlink() or not p.is_file():
            raise ValueError("Trecho inválido.")
        return p

    def dono_do_audio(self, digest):
        with self.trava:
            for i, v in self._ler()["vozes"].items():
                if any(a["sha256"] == digest for ver in v["versoes"].values() for a in ver["arquivos"]):
                    return i
        return None

    def listar(self):
        saida = []
        with self.trava:
            vozes = self._ler()["vozes"]
        for i, v in vozes.items():
            versoes = []
            for idioma, ver in v["versoes"].items():
                arquivos = [{k: a.get(k) for k in ("id", "nome", "estado", "erro", "separado", "duracao_s", "quando")} | {
                    "trechos": [{"url": "/api/r53/voz/%s/%s/%s.wav" % (i, idioma, t["sha"]), "inicio_s": t["inicio_s"], "fim_s": t["fim_s"]} for t in a["trechos"]]}
                    for a in ver["arquivos"]]
                p = ver["perfil"]
                versoes.append({"idioma": idioma, "nome": IDIOMAS[idioma], "arquivos": arquivos, "clone": v["nome"] + " (" + IDIOMAS[idioma] + ")",
                                "perfil": {k: p[k] for k in ("tom_hz", "segundos", "trechos", "descartados")} if p else None,
                                "vetor": p["vetor"] if p else None,
                                "amostras": ["/api/r53/voz/%s/%s/%s.wav" % (i, idioma, s) for s in (p or {}).get("referencias", [])]})
            saida.append({"id": i, "nome": v["nome"], "tipo": v["tipo"], "timbre": v["timbre"], "autorizado": v["autorizado"],
                          "criada": v["criada"], "versoes": versoes})
        return saida


def itens_catalogo(raiz):
    """Vozes desta área no mesmo catálogo das outras (favoritos, capas e revisão funcionam igual)."""
    d = ler_json(Path(raiz) / "dados_aprendizado" / "vozes_r53.json", {}).get("vozes", {})
    saida = []
    for i, v in d.items():
        amostras = [{"url": "/api/r53/voz/%s/%s/%s.wav" % (i, idioma, s), "nome": v["nome"] + " · " + IDIOMAS.get(idioma, idioma)}
                    for idioma, ver in v["versoes"].items() for s in ((ver.get("perfil") or {}).get("referencias") or [])[:4]]
        saida.append({"candidate_id": i, "nome": v["nome"], "original_name": v["nome"], "tipo": "voz",
                      "tags": [t for t in (v["tipo"], v["timbre"]) if t], "samples": amostras, "source_kind": "native_voice_profile", "area_r53": True})
    return saida
