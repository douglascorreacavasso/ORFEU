# -*- coding: utf-8 -*-
"""
aprender.py — APRENDER DE UM AUDIO (v1).

Fluxo (o que o Douglas pediu, 1a versao concreta e honesta):
  1. Recebe um audio.
  2. Analisa TUDO com o dna_sonoro (ritmo, EQ, volume, ambiencia, tom, voz...).
  3. Compara com o que JA sabe (banco vetorial: "isso parece com X que voce ja tem").
  4. Gera uma LISTA de cards do que "aprendeu", cada um com um perfil aplicavel.
  5. O usuario marca 👍/👎 em cada card -> vira o PERFIL DE GOSTO dele, e os 👍
     viram PRESETS que o app passa a aplicar no que gera.

O que ainda NAO faz (proximas versoes, honesto): quebrar em camadas e aprender
"tecnicas de melhor melodia", auto-testes, prever gosto. Aqui fica a base real.
"""
import os
import json
import time

RAIZ = os.path.dirname(os.path.abspath(__file__))
from data_root import learned_path
GOSTOS = learned_path(RAIZ, "gostos.json")           # perfil de gosto (👍/👎 agregado)
APRENDIDOS = learned_path(RAIZ, "aprendidos.json")   # historico de cards aprendidos


def _load(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def _save(caminho, dados):
    try:
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _nivel(v):
    """0..100 -> rotulo curto."""
    v = float(v or 0)
    if v < 33:
        return "baixo"
    if v < 66:
        return "medio"
    return "alto"


def _cards_do_dna(d):
    """Transforma o DNA (dict de numeros) em cards legiveis + perfil aplicavel.
    Cada card: {id, cat, titulo, detalhe, perfil, aplicavel}."""
    cards = []

    # --- Ritmo & andamento ---
    bpm = int(d.get("bpm", 0) or 0)
    if bpm:
        cards.append({
            "cat": "ritmo", "titulo": "Ritmo & andamento",
            "detalhe": "{} BPM · energia {} · ataque {}".format(
                bpm, _nivel(d.get("energia")), _nivel(d.get("ataque"))),
            "perfil": {"bpm": bpm, "energia": d.get("energia", 50)},
            "aplicavel": True})

    # --- Sonoridade (EQ) ---
    cards.append({
        "cat": "sonoridade", "titulo": "Sonoridade (EQ)",
        "detalhe": "graves {} · médios {} · agudos {} · brilho {}".format(
            _nivel(d.get("graves")), _nivel(d.get("medios")),
            _nivel(d.get("agudos")), _nivel(d.get("brilho"))),
        # perfil aplicavel: empurra o EQ do audio gerado na direcao da referencia
        "perfil": {"corpo": round((float(d.get("graves", 50)) - 50) / 10.0, 1),
                   "presenca": round((float(d.get("medios", 50)) - 50) / 12.0, 1),
                   "brilho": round((float(d.get("agudos", 50)) - 50) / 10.0, 1)},
        "aplicavel": True})

    # --- Volume & dinamica ---
    lufs = d.get("lufs")
    if lufs not in (None, "", 0):
        cards.append({
            "cat": "volume", "titulo": "Volume & dinâmica",
            "detalhe": "loudness {} LUFS · faixa dinâmica {} dB".format(
                lufs, d.get("faixa_dinamica")),
            "perfil": {"lufs_alvo": lufs, "compressor": max(0, 60 - float(d.get("faixa_dinamica", 12) or 12) * 3)},
            "aplicavel": True})

    # --- Ambiencia (reverb / espaco) ---
    amb = d.get("ambiencia", d.get("largura_estereo"))
    if amb not in (None, ""):
        cards.append({
            "cat": "ambiencia", "titulo": "Ambiência / espaço",
            "detalhe": "reverberação/espaço {}".format(_nivel(amb)),
            "perfil": {"reverb": round(float(amb or 0) * 0.6, 1)},
            "aplicavel": True})

    # --- Tom musical ---
    tom = d.get("tom") or d.get("escala")
    if tom:
        cards.append({
            "cat": "tom", "titulo": "Tom / escala musical",
            "detalhe": "tom aproximado: {}".format(tom),
            "perfil": {"tom": tom}, "aplicavel": False})

    # --- Voz / fala (se parece voz) ---
    tipo = str(d.get("tipo_provavel", "")).lower()
    if any(k in tipo for k in ("voz", "fala", "vocal", "cant")):
        cards.append({
            "cat": "voz", "titulo": "Voz / padrão de fala",
            "detalhe": "voz detectada · brilho {} · aspereza {} — dá pra clonar e imitar a cadência".format(
                _nivel(d.get("brilho")), _nivel(d.get("aspereza"))),
            "perfil": {"tipo": "voz", "brilho": d.get("brilho", 50)},
            "aplicavel": False})

    # --- Emocao / clima ---
    emo = d.get("emocao")
    if emo:
        cards.append({
            "cat": "emocao", "titulo": "Emoção / clima",
            "detalhe": "clima percebido: {}".format(emo),
            "perfil": {"emocao": emo}, "aplicavel": False})

    # id estavel por categoria
    for c in cards:
        c["id"] = c["cat"]
    return cards


def cards_de_tags(texto):
    """Detecta as tags/comandos (estilo Suno) usados numa letra de referencia e
    vira cards pra o usuario marcar 👍/👎. Os 👍 viram as TAGS FAVORITAS dele."""
    try:
        import tags_musicais as TM
    except Exception:
        return []
    r = TM.reconhecer(texto)
    # descricao por tag-base (antes do | ou :)
    def _base(t):
        return "[" + t.strip("[]").split("|")[0].split(":")[0].strip() + "]"
    descs = {}
    for it in TM._todas():
        descs[_base(it["tag"]).lower()] = it["descricao"]
    cards = []
    vistos = set()
    for tag in r.get("conhecidas", []):
        b = _base(tag)
        if b.lower() in vistos:
            continue
        vistos.add(b.lower())
        cards.append({"id": "tag:" + b, "cat": "tag:" + b, "titulo": b,
                      "detalhe": descs.get(b.lower(), "comando de música"),
                      "perfil": {"tag": b}, "aplicavel": True})
    return cards


_ROTULO_CAMADA = {"vocals": ("🎤", "Voz"), "drums": ("🥁", "Bateria"),
                  "bass": ("🎸", "Baixo"), "guitar": ("🎸", "Guitarra"),
                  "piano": ("🎹", "Piano"), "other": ("🎶", "Outros")}


def cards_de_camada(camada, d):
    """Um card resumindo o que a IA aprendeu de UMA camada (voz, bateria...)."""
    nome = str(camada).lower()
    emoji, rot = _ROTULO_CAMADA.get(nome, ("🎵", str(camada).title()))
    det = "graves {} · agudos {} · brilho {} · ataque {}".format(
        _nivel(d.get("graves")), _nivel(d.get("agudos")),
        _nivel(d.get("brilho")), _nivel(d.get("ataque")))
    return {"id": "camada:" + nome, "cat": "camada:" + nome,
            "titulo": "{} {}".format(emoji, rot), "detalhe": det,
            "perfil": {"corpo": round((float(d.get("graves", 50)) - 50) / 10.0, 1),
                       "brilho": round((float(d.get("agudos", 50)) - 50) / 10.0, 1)},
            "aplicavel": True}


def tags_favoritas():
    """As tags que o usuario mais curtiu (👍), pra sugerir/inserir rapido."""
    g = _load(GOSTOS, {"gostei": {}})
    favs = [(k[4:], v) for k, v in g.get("gostei", {}).items()
            if k.startswith("tag:") and v > 0]
    return sorted(favs, key=lambda kv: -kv[1])


def aprender(url, dna_dict, similares=None):
    """Recebe o DNA ja calculado (pra nao recalcular) + opcional lista de similares.
    Gera os cards, registra no historico e devolve pro front mostrar."""
    cards = _cards_do_dna(dna_dict)
    registro = {
        "url": url, "quando": time.time(),
        "resumo": dna_dict.get("resumo") or "",
        "cards": cards,
        "parecidos": similares or [],
    }
    hist = _load(APRENDIDOS, [])
    hist.insert(0, registro)
    _save(APRENDIDOS, hist[:200])
    return registro


def feedback(card_id, cat, positivo, perfil=None, titulo=""):
    """Registra 👍/👎 de um card no PERFIL DE GOSTO. Os 👍 acumulam e viram
    a preferencia que o app usa. Retorna o estado atual do gosto pra aquela categoria."""
    g = _load(GOSTOS, {"gostei": {}, "nao_gostei": {}, "presets": {}})
    alvo = "gostei" if positivo else "nao_gostei"
    outro = "nao_gostei" if positivo else "gostei"
    g[alvo][cat] = g[alvo].get(cat, 0) + 1
    if cat in g[outro]:
        g[outro][cat] = max(0, g[outro][cat] - 1)
    # 👍 num card aplicavel guarda o perfil como preset reutilizavel
    if positivo and perfil:
        g.setdefault("presets", {})[cat] = {"titulo": titulo, "perfil": perfil,
                                            "quando": time.time()}
    _save(GOSTOS, g)
    return {"cat": cat, "gostei": g["gostei"].get(cat, 0),
            "nao_gostei": g["nao_gostei"].get(cat, 0)}


def gostos():
    """Perfil de gosto atual: o que ele mais curtiu, e os presets aprendidos."""
    g = _load(GOSTOS, {"gostei": {}, "nao_gostei": {}, "presets": {}})
    favoritos = sorted(g.get("gostei", {}).items(), key=lambda kv: -kv[1])
    return {"favoritos": favoritos, "presets": g.get("presets", {}),
            "gostei": g.get("gostei", {}), "nao_gostei": g.get("nao_gostei", {})}


def perfil_aplicavel():
    """Junta os perfis dos cards que o usuario CURTIU (👍) num unico dict de
    parametros pra aplicar no que o app gera (EQ + reverb + compressor...)."""
    g = _load(GOSTOS, {"presets": {}})
    combinado = {}
    for cat, p in (g.get("presets") or {}).items():
        for k, v in (p.get("perfil") or {}).items():
            if isinstance(v, (int, float)):
                combinado[k] = v
    return combinado
