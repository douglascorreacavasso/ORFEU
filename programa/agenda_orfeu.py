# -*- coding: utf-8 -*-
"""
agenda_orfeu.py - AGENDA do Orquestrador funcionando de verdade (01/12/2026; antes ela só anotava na tela).

Cada tarefa agendada é um FLUXO DE NÓS (o mesmo do editor do Orquestrador: {nos, arestas}) + quando rodar:
  - "agora"        : roda já;
  - "ao_ligar"     : roda cada vez que o ORFEU abre;
  - "horario"      : roda uma vez no dia/hora marcados (HH:MM; se a hora já passou hoje, amanhã);
  - "diario"       : roda todo dia na hora marcada.
Quem roda é uma linha de fundo do próprio servidor do ORFEU, chamando as MESMAS rotas que a tela usa (cada passo grava no
grafo como sempre). Só roda enquanto o ORFEU estiver aberto: isso é dito na tela.
Resultado: o arquivo final vai para Downloads\\ORFEU_AGENDA e fica anotado na tarefa.
"""
import datetime
import json
import os
import shutil
import threading
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
ARQ = data_path(AQUI, "dados_aprendizado", "agenda_orfeu.json")
SAIDA = os.path.join(os.path.expanduser("~"), "Downloads", "ORFEU_AGENDA")
_trava = threading.Lock()
_app = None
ACAB = "Masterizar (alto e limpo)"


def _ler():
    try:
        return json.load(open(ARQ, encoding="utf-8"))
    except Exception:
        return []


def _gravar(lst):
    os.makedirs(os.path.dirname(ARQ), exist_ok=True)
    tmp = ARQ + ".tmp"
    json.dump(lst, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, ARQ)


def proxima(t, agora=None):
    agora = agora or datetime.datetime.now()
    q = t.get("quando")
    if q in ("agora",):
        return agora if not t.get("ultima") else None
    if q == "ao_ligar":
        return agora if t.get("ultima_ligacao") != _LIGOU else None
    try:
        hh, mm = [int(x) for x in (t.get("hora") or "03:00").split(":")[:2]]
    except Exception:
        hh, mm = 3, 0
    alvo = agora.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if q == "horario":
        if t.get("ultima"):
            return None
        criada = datetime.datetime.fromisoformat(t["criada"])
        if alvo < criada:
            alvo += datetime.timedelta(days=1)
        return alvo
    if q == "diario":
        if t.get("ultima") and t["ultima"][:10] == agora.strftime("%Y-%m-%d"):
            return alvo + datetime.timedelta(days=1)
        if not t.get("ultima") and alvo < datetime.datetime.fromisoformat(t["criada"]):
            return alvo + datetime.timedelta(days=1)          # criada depois da hora de hoje: começa amanhã
        return alvo
    return None


_LIGOU = datetime.datetime.now().isoformat(timespec="seconds")


def listar():
    with _trava:
        lst = _ler()
    agora = datetime.datetime.now()
    for t in lst:
        p = proxima(t, agora)
        t["proxima"] = p.strftime("%d/%m %H:%M") if p else None
    return lst


def criar(fluxo, quando, hora=None, nome=""):
    t = {"id": uuid.uuid4().hex[:10], "nome": (nome or "Fluxo")[:80], "fluxo": fluxo, "quando": quando, "hora": hora,
         "criada": datetime.datetime.now().isoformat(timespec="seconds"), "ultima": None, "resultado": None}
    with _trava:
        lst = _ler()
        lst.append(t)
        _gravar(lst)
    return t


def apagar(tid):
    with _trava:
        lst = [t for t in _ler() if t["id"] != tid]
        _gravar(lst)


# ------------------------------------------------------------------ rodar um fluxo (as mesmas rotas da tela)
def _post(rota, corpo):
    c = _app.test_client()
    r = c.post(rota, json=corpo)
    d = r.get_json(silent=True) or {}
    if r.status_code >= 400 or d.get("erro"):
        raise RuntimeError(d.get("erro") or f"HTTP {r.status_code}")
    return d


def _passo(n, entrada):
    p = n.get("params") or {}
    t = n.get("tipo")
    if t == "biblioteca":
        if not p.get("url"):
            raise RuntimeError("sem música escolhida")
        return p["url"]
    if t == "gerar":
        d = _post("/api/musica", {"estilo": p.get("estilo") or "pop", "letra": p.get("letra") or "", "duracao": p.get("duracao") or 60,
                                  "versoes": 1, "instrumental": not p.get("letra")})
        return (d.get("urls") or [d.get("url")])[0]
    if t == "limpar":
        return _post("/api/melhorar", {"url": entrada, "tipo": "Limpar ruido"})["url"]
    if t == "master":
        return _post("/api/melhorar", {"url": entrada, "tipo": p.get("tipo") or ACAB})["url"]
    if t in ("final_suave", "fade_out", "fade_in", "cortar", "velocidade"):
        return _post("/api/editar_musica", {"url": entrada, "op": t, "params": p})["url"]
    if t == "faixa":
        d = _post("/api/extrair_url", {"url": entrada})
        f = next((x for x in d.get("faixas", []) if x.get("nome") == p.get("faixa")), None)
        if not f:
            raise RuntimeError("faixa não saiu")
        return f["url"]
    if t == "midi":
        d = _post("/api/midi_faixa", {"url": entrada, "nome": p.get("tipo_faixa") or "vocals"})
        return d.get("url")
    if t == "baixar":
        return entrada
    raise RuntimeError("nó desconhecido: " + str(t))


def rodar_fluxo(fluxo, resolver):
    entra = {a["para"]: a["de"] for a in fluxo.get("arestas", [])}
    nos = fluxo.get("nos", [])
    feito, saida, ordem, mudou = set(), {}, [], True
    while mudou:
        mudou = False
        for n in nos:
            if n["id"] in feito:
                continue
            de = entra.get(n["id"])
            if n.get("tipo") in ("biblioteca", "gerar") or (de and de in feito):
                feito.add(n["id"]); ordem.append(n); mudou = True
    rel = []
    for n in ordem:
        de = entra.get(n["id"])
        if de and not saida.get(de):
            rel.append(f"{n.get('tipo')}: pulado (o de antes falhou)")
            continue
        try:
            u = _passo(n, saida.get(de))
            saida[n["id"]] = u or saida.get(de)
            rel.append(f"{n.get('tipo')}: ok")
        except Exception as e:
            rel.append(f"{n.get('tipo')}: falhou ({str(e)[:80]})")
    finais = [saida[n["id"]] for n in ordem if n.get("tipo") == "baixar" and saida.get(n["id"])] or \
             ([saida[ordem[-1]["id"]]] if ordem and saida.get(ordem[-1]["id"]) else [])
    copiados = []
    os.makedirs(SAIDA, exist_ok=True)
    for u in finais:
        cam = resolver(u)
        if cam and os.path.exists(cam):
            dst = os.path.join(SAIDA, time.strftime("%Y%m%d_%H%M_") + os.path.basename(cam))
            shutil.copyfile(cam, dst)
            copiados.append(dst)
    return {"passos": rel, "arquivos": copiados}


def _laco(resolver):
    while True:
        try:
            agora = datetime.datetime.now()
            with _trava:
                lst = _ler()
            for t in lst:
                p = proxima(t, agora)
                if p and p <= agora:
                    r = rodar_fluxo(t.get("fluxo") or {}, resolver)
                    with _trava:
                        lst2 = _ler()
                        for x in lst2:
                            if x["id"] == t["id"]:
                                x["ultima"] = datetime.datetime.now().isoformat(timespec="seconds")
                                x["ultima_ligacao"] = _LIGOU
                                x["resultado"] = r
                        _gravar(lst2)
        except Exception as e:
            print("agenda:", repr(e), flush=True)
        time.sleep(30)


def ligar(app, resolver):
    global _app
    if _app is not None:
        return
    _app = app
    threading.Thread(target=_laco, args=(resolver,), daemon=True, name="agenda_orfeu").start()
