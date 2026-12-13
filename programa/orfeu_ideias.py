# -*- coding: utf-8 -*-
"""
orfeu_ideias.py - ideias de FALA para o Orfeu ler (15/11/2026).

O Douglas autorizou um modelo pequeno de linguagem natural so como AUXILIAR:
ele sugere o texto, o Orfeu le com a voz. Usa o gemma3:4b que JA esta no PC
(Ollama), sem baixar nada. O que o modelo escreve entra no grafo do Orfeu so
como 'modelo_externo_alvo' (arquivo de referencia), nunca como conhecimento.
"""
import os
import re
import json
import time
import subprocess
import urllib.request

OLLAMA = os.environ.get("ORFEU_OLLAMA", "http://127.0.0.1:11434")
MODELO = os.environ.get("ORFEU_MODELO_FALA", "gemma3:4b")
EXE = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Programs", "Ollama", "ollama.exe")
PASTA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\ideias_de_fala"

ESTILOS = {
    "anuncio": "anúncio de rádio animado e convincente, com chamada para ação no fim",
    "misterio": "narração de mistério, frases curtas, suspense, clima sombrio",
    "calma": "fala calma e acolhedora, ritmo lento, palavras suaves",
    "epica": "narração épica de trailer de filme, grandiosa e intensa",
    "noticia": "locução de notícia, clara, neutra e objetiva",
    "historia": "narração de história para ouvir, envolvente, com começo, meio e fim",
    "meditacao": "condução de relaxamento e respiração, frases curtas e pausas",
    "alegre": "fala alegre e simpática, energia positiva",
}


def _vivo():
    try:
        urllib.request.urlopen(OLLAMA + "/api/tags", timeout=2)
        return True
    except Exception:
        return False


def garantir_servidor(espera=60):
    """Liga o Ollama se estiver desligado (processo do proprio Orfeu)."""
    if _vivo():
        return None
    if not os.path.exists(EXE):
        raise RuntimeError("Ollama nao encontrado no PC.")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.Popen([EXE, "serve"], creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t = time.time()
    while time.time() - t < espera:
        if _vivo():
            return p
        time.sleep(1)
    raise RuntimeError("O Ollama nao respondeu.")


def _limpar(t):
    t = re.sub(r"\*\*?|__|#+\s*|`", "", t or "")
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    t = re.sub(r"^\s*(texto|locu[cç][aã]o|fala|aqui est[aá])[^:\n]{0,40}:\s*", "", t, flags=re.I | re.M)
    # indicacao de cena entre parenteses/colchetes nao e fala: "(Efeitos sonoros: ...)", "(som de forno)", "[musica]"
    t = re.sub(r"[\(\[]\s*(pausa|risos|m[uú]sica|efeitos?|som|sons|trilha|locutor|narrador|vinheta|fundo|sfx|ru[ií]do)[^)\]]*[\)\]]", "...", t, flags=re.I)
    t = "".join(c for c in t if ord(c) <= 0xFFFF and not (0x2600 <= ord(c) <= 0x27BF))
    t = re.sub(r"\s*\.{3,}\s*\.+", "...", t)            # "já ...." -> "já..."
    t = re.sub(r"^\s*\.{3,}\s*$", "", t, flags=re.M)      # linha que era so a cena
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip().strip('"“”')


def sugerir(tema, estilo="anuncio", segundos=30, idioma="pt", temperatura=0.8, log=print):
    """Devolve {texto, estilo, modelo, palavras, arquivo}."""
    tema = (tema or "").strip()[:300]
    if not tema:
        raise ValueError("Escreva o tema da fala.")
    est = ESTILOS.get(estilo, estilo or ESTILOS["anuncio"])
    palavras = max(12, min(400, int(segundos * 2.4)))
    prompt = ("Escreva SOMENTE o texto que um locutor vai ler em voz alta, em português do Brasil. "
              "Estilo: {est}. Tema: {tema}. Tamanho: cerca de {n} palavras (uns {s} segundos falando). "
              "Regras: sem título, sem aspas, sem emojis, sem listas, sem marcações como (pausa) ou [música], "
              "sem asteriscos. Escreva números por extenso. Frases naturais de se falar."
              ).format(est=est, tema=tema, n=palavras, s=int(segundos))
    garantir_servidor()
    corpo = {"model": MODELO, "prompt": prompt, "stream": False, "keep_alive": "2m",   # solta a placa de video logo

             "options": {"temperature": float(temperatura), "num_predict": int(palavras * 3)}}
    req = urllib.request.Request(OLLAMA + "/api/generate", data=json.dumps(corpo).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        bruto = json.loads(r.read().decode("utf-8")).get("response", "")
    texto = _limpar(bruto)
    os.makedirs(PASTA, exist_ok=True)
    arq = os.path.join(PASTA, "ideia_{}.txt".format(int(time.time() * 1000)))
    with open(arq, "w", encoding="utf-8") as f:
        f.write(texto)
    return {"texto": texto, "estilo": estilo, "modelo": MODELO, "palavras": len(texto.split()), "arquivo": arq}


def melhorar_para_vender(texto, temperatura=0.6, log=print):
    """16/11/2026 - pilar 3: reescreve o anuncio do Douglas para VENDER mais, sem
    inventar nada: mesmos produtos, precos, datas e nomes. Devolve o texto novo."""
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("Escreva o texto do anuncio.")
    n = len(texto.split())
    prompt = ("Reescreva este anúncio para rádio em português do Brasil para que ele VENDA mais: comece chamando a atenção, "
              "mostre o benefício, deixe a oferta clara e termine com uma chamada para agir. REGRAS: mantenha exatamente os mesmos "
              "produtos, nomes, preços, números e datas (não invente desconto, preço, prazo ou brinde); tamanho parecido "
              "(entre {a} e {b} palavras); sem título, sem aspas, sem emojis, sem listas, sem indicação de som entre parênteses. "
              "Responda só com o texto. Anúncio original: {t}").format(a=int(n * 0.8), b=int(n * 1.4) + 5, t=texto)
    garantir_servidor()
    corpo = {"model": MODELO, "prompt": prompt, "stream": False, "keep_alive": "2m",
             "options": {"temperature": float(temperatura), "num_predict": int(n * 4 + 60)}}
    req = urllib.request.Request(OLLAMA + "/api/generate", data=json.dumps(corpo).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        novo = _limpar(json.loads(r.read().decode("utf-8")).get("response", ""))
    # guarda: se sumiu algum numero/preco do original, fica com o original
    nums = re.findall(r"\d+(?:[.,]\d+)?", texto)
    if any(x not in novo for x in nums):
        log("melhorar: o auxiliar mudou numeros/precos; mantive o texto original")
        return texto, False
    return novo, True