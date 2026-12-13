# -*- coding: utf-8 -*-
"""
audio_brain.py - AUDIO BRAIN (ORFEU v8): o cerebro que interpreta e planeja.

O Brain NUNCA gera audio e NUNCA chama modelo de IA. Ele so PENSA: le o pedido
do usuario em linguagem natural, consulta as preferencias aprendidas e o
historico, e devolve um PLANO estruturado (que motor usar, com quais
parametros, e a sequencia de etapas). Quem executa e o backend/workflow.

HONESTO sobre o que este "cerebro" e:
  NAO e uma LLM. E um interpretador POR REGRAS (palavras-chave + heuristicas)
  que roda instantaneo e 100% offline. Ele acerta pedidos tipicos ("faca um
  jingle de radio masculino animado") porque casa padroes conhecidos. Para
  pedidos muito abertos/ambiguos ele diz o que entendeu e o que ficou em
  aberto, em vez de fingir certeza. E deliberadamente transparente: o plano
  vem com um campo "porque" explicando cada decisao.

Consome: config (preferencias), aprendizado (presets/gosto). Sem dependencias
pesadas - roda sempre.
"""

import re
import unicodedata

import config as CFG

try:
    import aprendizado as AP
except Exception:
    AP = None


# --------------------------------------------------------- dicionarios de intencao
_GENEROS = {
    "rock": ["rock", "metal", "punk", "grunge"],
    "pop": ["pop", "popzinho"],
    "trap": ["trap", "trapzin"],
    "funk": ["funk", "funkzin", "baile"],
    "sertanejo": ["sertanejo", "modao", "moda de viola", "country"],
    "gospel": ["gospel", "louvor", "adoracao", "worship"],
    "lofi": ["lofi", "lo-fi", "chill", "relax"],
    "eletronica": ["eletronica", "edm", "house", "techno", "trance", "dance"],
    "cinematic": ["cinematic", "cinematografico", "trilha", "epico", "orquestra", "orquestral"],
    "reggae": ["reggae", "roots"],
    "bossa": ["bossa", "bossa nova", "jazz", "samba"],
    "phonk": ["phonk", "drift"],
}

_EMOCOES = {
    "animado": ["animado", "alegre", "feliz", "energetico", "empolgante", "festa"],
    "triste": ["triste", "melancolico", "nostalgico", "saudade", "chorar"],
    "sombrio": ["sombrio", "dark", "tenso", "assustador", "medo", "terror"],
    "romantico": ["romantico", "amor", "paixao", "apaixonado"],
    "epico": ["epico", "grandioso", "impactante", "heroico", "poderoso"],
    "calmo": ["calmo", "tranquilo", "suave", "relaxante", "meditacao", "paz"],
    "agressivo": ["agressivo", "raiva", "pesado", "bravo", "forte"],
}

_USOS = {
    "radio": ["radio", "jingle", "spot", "propaganda de radio"],
    "propaganda": ["propaganda", "comercial", "anuncio", "publicidade", "venda", "vender"],
    "podcast": ["podcast", "episodio", "programa"],
    "cinema": ["cinema", "filme", "trailer", "teaser"],
    "tiktok": ["tiktok", "reels", "shorts", "viral"],
    "narracao": ["narracao", "narrador", "audiobook", "audiolivro", "contar historia"],
    "meditacao": ["meditacao", "relaxamento", "sono", "dormir", "mindfulness"],
}

_VOZ_GEN = {
    "masculina": ["masculina", "homem", "masculino", "voz de homem", "grave", "locutor"],
    "feminina": ["feminina", "mulher", "feminino", "voz de mulher", "locutora"],
}

_TIPO = {
    "musica": ["musica", "cancao", "beat", "instrumental", "trilha", "faixa",
               "cantar", "canta", "jingle", "spot", "compor", "compoe"],
    "voz": ["voz", "fala", "narracao", "locucao", "ler ", "falar", "dublagem",
            "audio de texto", "narrar", "locutar",
            # 10/11/2026 (auditoria: 10 de 27 pedidos entendidos errado)
            "narre", "narra ", "le ", "leia", "leitura", "poema", "historia",
            "anuncio", "podcast", "audiolivro", "audiobook", "locutor", "locutora", "diga ", "fale"],
    "limpeza": ["limpar", "limpa", "remover ruido", "tirar ruido", "remove o ruido",
                "denoise", "eco ", "eco da", "restaurar", "chiado", "melhorar o audio",
                "tirar barulho", "remover barulho", "remove o barulho", "barulho de fundo",
                "ruido", "zumbido", "estalo", "reverb da sala"],
    "separacao": ["separar", "separa ", "stems", "acapela", "acapella", "karaoke",
                  "instrumental de", "tirar voz", "tira a voz", "extrair", "extrai ",
                  "isolar", "isola", "so o instrumental", "so a voz", "so a bateria",
                  "so o baixo", "tirar a bateria", "sem a voz"],
    "analise": ["analisar", "analisa ", "analise ", "bpm", "tom da", "tom dessa", "tom desse",
                "engenharia reversa", "que tom", "qual o tom", "qual tom", "que bpm",
                "detectar tom", "descobrir o tom", "descobre o tom", "mede ", "medir",
                "volume dessa", "volume desse", "loudness", "lufs", "andamento"],
}


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def _achar(texto, dicionario):
    # 10/11/2026: casa no INICIO de palavra ("eco" nao casa mais "economia",
    # "le " nao casa "ele "). Termo com espaco no fim = palavra inteira.
    t = " " + _sem_acento(texto.lower()) + " "
    t = re.sub(r"[^a-z0-9]+", " ", t)
    achados = []
    for chave, termos in dicionario.items():
        for termo in termos:
            termo_n = re.sub(r"[^a-z0-9 ]+", " ", _sem_acento(termo.lower()))
            if termo.endswith(" "):
                ok = (" " + termo_n.strip() + " ") in t
            else:
                ok = (" " + termo_n.strip()) in t
            if ok:
                achados.append(chave)
                break
    return achados


def interpretar(pedido):
    """
    Recebe o pedido em texto livre e devolve um PLANO estruturado + explicacoes.
    Nunca gera audio. So decide o QUE fazer.
    """
    texto = (pedido or "").strip()
    if not texto:
        return {"erro": "Escreva o que voce quer que o ORFEU faca."}

    porque = []          # trilha de raciocinio (transparencia)
    aberto = []          # o que ficou ambiguo/assumido

    # 1) tipo de tarefa
    tipos = _achar(texto, _TIPO)
    if not tipos:
        tipo = "musica"
        aberto.append("Nao ficou claro o tipo; assumi MUSICA (padrao).")
    else:
        # prioridade: acoes de edicao (limpeza/separacao/analise) sao mais
        # especificas e ganham de musica/voz quando aparecem juntas.
        tipo = "musica"
        for pref in ("limpeza", "separacao", "analise", "voz", "musica"):
            if pref in tipos:
                tipo = pref
                break
        porque.append("Tipo detectado: {} (palavras-chave no pedido).".format(tipo))

    plano = {"tipo": tipo, "pedido": texto, "etapas": [], "parametros": {},
             "porque": porque, "em_aberto": aberto}

    prefs = CFG.obter()

    if tipo == "musica":
        _plano_musica(texto, plano, prefs, porque, aberto)
    elif tipo == "voz":
        _plano_voz(texto, plano, prefs, porque, aberto)
    elif tipo == "limpeza":
        plano["etapas"] = [{"motor": "limpa", "acao": "voz_limpa"}]
        porque.append("Pedido de limpeza -> Motor LIMPA (cadeia de restauracao).")
    elif tipo == "separacao":
        plano["etapas"] = [{"motor": "demucs", "acao": "stems"}]
        porque.append("Pedido de separacao -> Demucs (stems).")
    elif tipo == "analise":
        plano["etapas"] = [{"motor": "analise", "acao": "dna_sonoro"}]
        porque.append("Pedido de analise -> Engenharia reversa + DNA Sonoro.")

    return plano


def _plano_musica(texto, plano, prefs, porque, aberto):
    generos = _achar(texto, _GENEROS)
    emocoes = _achar(texto, _EMOCOES)
    usos = _achar(texto, _USOS)
    voz_gen = _achar(texto, _VOZ_GEN)

    genero = generos[0] if generos else None
    if not genero:
        # tenta puxar do gosto aprendido
        genero = _genero_preferido() or "pop"
        aberto.append("Genero nao dito; usei '{}' (preferencia/padrao).".format(genero))
    else:
        porque.append("Genero: {}.".format(genero))

    emocao = emocoes[0] if emocoes else "animado"
    if emocoes:
        porque.append("Clima: {}.".format(emocao))

    # BPM sugerido pela emocao
    bpm = {"animado": 128, "epico": 90, "triste": 70, "calmo": 65,
           "sombrio": 80, "romantico": 75, "agressivo": 140}.get(emocao, 100)
    # tom sugerido pela emocao (maior x menor)
    menor = emocao in ("triste", "sombrio", "agressivo")

    instrumental = any(p in texto.lower() for p in ["instrumental", "sem voz", "sem vocal", "so a musica"])

    plano["parametros"] = {
        "estilo": genero, "bpm": bpm, "emocao": emocao,
        "instrumental": instrumental,
    }

    etapas = [{"motor": "ace_step", "acao": "gerar_musica",
               "params": {"estilo": genero, "bpm": bpm}}]

    # se for propaganda/jingle e nao for instrumental, precisa de locucao + mix
    if usos and usos[0] in ("radio", "propaganda") and not instrumental:
        gen = voz_gen[0] if voz_gen else "masculina"
        if not voz_gen:
            aberto.append("Voz nao especificada; usei {}.".format(gen))
        etapas.append({"motor": "piper", "acao": "locucao",
                       "params": {"genero_voz": gen, "ambiente": "Propaganda / Radio"}})
        etapas.append({"motor": "mixer", "acao": "juntar_locucao_musica"})
        etapas.append({"motor": "orfeu_lab", "acao": "masterizar",
                       "params": {"tipo": "Voz de radio (clara)"}})
        porque.append("Uso '{}': musica + locucao {} + mix + master.".format(usos[0], gen))

    plano["etapas"] = etapas


def _plano_voz(texto, plano, prefs, porque, aberto):
    voz_gen = _achar(texto, _VOZ_GEN)
    usos = _achar(texto, _USOS)
    emocoes = _achar(texto, _EMOCOES)

    gen = voz_gen[0] if voz_gen else "masculina"
    if not voz_gen:
        aberto.append("Genero da voz nao dito; usei {}.".format(gen))

    ambiente = "Nenhum"
    if usos:
        u = usos[0]
        ambiente = {"radio": "Propaganda / Radio", "propaganda": "Propaganda / Radio",
                    "podcast": "Podcast (limpo)", "cinema": "Cinematico (grave/eco)",
                    "narracao": "Podcast (limpo)", "meditacao": "Sussurro / intimo"}.get(u, "Nenhum")
        porque.append("Uso '{}' -> ambiencia '{}'.".format(u, ambiente))

    plano["parametros"] = {"genero_voz": gen, "ambiente": ambiente,
                           "emocao": emocoes[0] if emocoes else "neutro"}
    plano["etapas"] = [{"motor": "piper", "acao": "locucao",
                        "params": {"genero_voz": gen, "ambiente": ambiente}}]
    if usos and usos[0] in ("radio", "propaganda"):
        plano["etapas"].append({"motor": "orfeu_lab", "acao": "masterizar",
                                "params": {"tipo": "Voz de radio (clara)"}})


def _genero_preferido():
    """Le do aprendizado qual genero o usuario mais usou, se houver dado."""
    if not AP:
        return None
    try:
        presets = AP.carregar_presets()
        # heuristica simples: se algum preset menciona genero no nome
        contagem = {}
        for nome in presets:
            for g in _GENEROS:
                if g in nome.lower():
                    contagem[g] = contagem.get(g, 0) + presets[nome].get("usos", 0) + 1
        if contagem:
            return max(contagem, key=contagem.get)
    except Exception:
        pass
    return None


def explicar(plano):
    """Texto legivel do plano, para mostrar ao usuario antes de executar."""
    if plano.get("erro"):
        return plano["erro"]
    linhas = ["Entendi: {}".format(plano["pedido"]),
              "Tipo: {}".format(plano["tipo"])]
    if plano.get("parametros"):
        p = plano["parametros"]
        linhas.append("Parametros: " + ", ".join("{}={}".format(k, v) for k, v in p.items()))
    linhas.append("Plano de execucao:")
    for i, et in enumerate(plano.get("etapas", []), 1):
        linhas.append("  {}. {} -> {}".format(i, et.get("motor", "?"), et.get("acao", "?")))
    if plano.get("porque"):
        linhas.append("Porque: " + " ".join(plano["porque"]))
    if plano.get("em_aberto"):
        linhas.append("Assumi (confira): " + " ".join(plano["em_aberto"]))
    return "\n".join(linhas)
