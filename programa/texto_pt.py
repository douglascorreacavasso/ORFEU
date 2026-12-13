# -*- coding: utf-8 -*-
"""
texto_pt.py - prepara texto em portugues para a voz LER certo (10/11/2026).

Achado da auditoria: a voz lia "R$ 45,90", "14h30", "10/11/2026", "75%", "1º",
"Dr.", "INSS" e emoji de forma errada ou pulava. Aqui o texto vira palavras
faladas ANTES de ir para o Piper/XTTS. Feito sem modelo, so regras de escrita.
"""
import re
import unicodedata

_UN = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez",
       "onze", "doze", "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
_UN_F = {"um": "uma", "dois": "duas"}
_DZ = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
_CT = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos",
       "setecentos", "oitocentos", "novecentos"]
_MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
          "setembro", "outubro", "novembro", "dezembro"]
_ORD_U = ["", "primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto", "sétimo", "oitavo", "nono"]
_ORD_D = ["", "décimo", "vigésimo", "trigésimo", "quadragésimo", "quinquagésimo", "sexagésimo",
          "septuagésimo", "octogésimo", "nonagésimo"]
_LETRAS = {"a": "á", "b": "bê", "c": "cê", "d": "dê", "e": "é", "f": "éfe", "g": "gê", "h": "agá",
           "i": "i", "j": "jota", "k": "cá", "l": "éle", "m": "ême", "n": "ene", "o": "ó", "p": "pê",
           "q": "quê", "r": "érre", "s": "ésse", "t": "tê", "u": "u", "v": "vê", "w": "dáblio",
           "x": "xis", "y": "ípsilon", "z": "zê"}
_ABREV = [(r"\bDra\.", "doutora"), (r"\bDr\.", "doutor"), (r"\bSra\.", "senhora"), (r"\bSrta\.", "senhorita"),
          (r"\bSr\.", "senhor"), (r"\bProfa\.", "professora"), (r"\bProf\.", "professor"),
          (r"\bAv\.", "avenida"), (r"\bn[º°]\s*", "número "), (r"\bEng\.", "engenheiro"),
          (r"\bEtc\.?", "etcétera"), (r"\betc\.?", "etcétera"), (r"\bkm/h\b", "quilômetros por hora"),
          (r"\bkm\b", "quilômetros"), (r"\bkg\b", "quilos"), (r"\bmin\b", "minutos")]
_PRONUNCIAVEIS = {"ONU", "PIX", "OAB", "ENEM", "SUS", "FIFA", "NASA", "UNESCO", "PETROBRAS", "ANVISA", "DETRAN",
                  "OK", "CEP", "MEC", "SESC", "SENAI", "SEBRAE", "IBAMA", "INPE", "IPVA", "IPTU", "UNICEF"}


def numero(n, fem=False):
    n = int(n)
    if n < 0:
        return "menos " + numero(-n, fem)
    if n < 20:
        w = _UN[n]
        return _UN_F.get(w, w) if fem else w
    if n < 100:
        d, u = divmod(n, 10)
        return _DZ[d] + ("" if u == 0 else " e " + numero(u, fem))
    if n == 100:
        return "cem"
    if n < 1000:
        c, r = divmod(n, 100)
        cent = _CT[c]
        if fem and c in (2, 3, 4, 5, 6, 7, 8, 9):
            cent = cent[:-2] + "as"
        return cent + ("" if r == 0 else " e " + numero(r, fem))
    for div, sing, plur in ((10 ** 9, "um bilhão", "bilhões"), (10 ** 6, "um milhão", "milhões"), (1000, "mil", "mil")):
        if n >= div:
            q, r = divmod(n, div)
            if div == 1000:
                cab = "mil" if q == 1 else numero(q, fem) + " mil"
            else:
                cab = sing if q == 1 else numero(q) + " " + plur
            if r == 0:
                return cab
            liga = " e " if (r < 100 or r % 100 == 0) else " "
            return cab + liga + numero(r, fem)
    return str(n)


def ordinal(n, fem=False):
    n = int(n)
    if n <= 0 or n >= 100:
        return numero(n)
    d, u = divmod(n, 10)
    w = " ".join(x for x in (_ORD_D[d], _ORD_U[u]) if x)
    if fem:
        w = " ".join(p[:-1] + "a" if p.endswith("o") else p for p in w.split())
    return w


def _decimal(txt):
    inteiro, _, frac = txt.partition(",")
    inteiro = inteiro.replace(".", "")
    s = numero(inteiro)
    if frac:
        s += " vírgula " + (" ".join(numero(c) for c in frac) if frac.startswith("0") else numero(frac))
    return s


def _soletrar(sigla):
    return " ".join(_LETRAS.get(c.lower(), c) for c in sigla)


def _sem_emoji(t):
    out = []
    for ch in t:
        cat = unicodedata.category(ch)
        if ord(ch) > 0xFFFF or cat in ("So", "Sk", "Cs") or 0x2600 <= ord(ch) <= 0x27BF or 0xFE00 <= ord(ch) <= 0xFE0F:
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def preparar(texto):
    """Texto escrito -> texto falado (portugues)."""
    if not texto:
        return texto
    t = _sem_emoji(texto)
    t = t.replace("—", ", ").replace("–", " a ").replace("…", "...")
    # dinheiro: R$ 45,90 / R$ 1.200 / R$ 0,50
    def _real(m):
        inteiro = m.group(1).replace(".", "")
        cent = m.group(2)
        partes = []
        if int(inteiro) > 0 or not cent:
            partes.append(numero(inteiro) + (" real" if int(inteiro) == 1 else " reais"))
        if cent and int(cent) > 0:
            c = int(cent.ljust(2, "0")[:2])
            partes.append(numero(c) + (" centavo" if c == 1 else " centavos"))
        return " e ".join(partes)
    t = re.sub(r"R\$\s*(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,2}))?", _real, t)
    # horas: 14h30, 14h, 14:30 (so quando parece hora)
    def _hora(m):
        h, mi = int(m.group(1)), m.group(2)
        s = numero(h, fem=True) + (" hora" if h == 1 else " horas")
        if mi and int(mi) > 0:
            s += " e " + numero(mi) + (" minuto" if int(mi) == 1 else " minutos")
        return s
    t = re.sub(r"\b([01]?\d|2[0-3])h(?:([0-5]\d)(?:min)?)?\b", _hora, t)
    t = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b(?!:)", _hora, t)
    # datas: 10/11/2026, 10/11
    def _data(m):
        d, me, a = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= d <= 31 and 1 <= me <= 12):
            return m.group(0)
        s = ("primeiro" if d == 1 else numero(d)) + " de " + _MESES[me - 1]
        if a:
            a = int(a) + (2000 if len(a) == 2 else 0)
            s += " de " + numero(a)
        return s
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b", _data, t)
    # porcentagem
    t = re.sub(r"(\d+(?:,\d+)?)\s?%", lambda m: _decimal(m.group(1)) + " por cento", t)
    # ordinais 1º 2ª 3o
    t = re.sub(r"\b(\d{1,2})\s?[º°o]\b", lambda m: ordinal(m.group(1)), t)
    t = re.sub(r"\b(\d{1,2})\s?[ªa]\b(?=\s|$|[,.!?])", lambda m: ordinal(m.group(1), fem=True), t)
    # abreviacoes
    for padrao, falado in _ABREV:
        t = re.sub(padrao, falado, t)
    # telefone / sequencias longas de digitos com espacos: digito a digito
    t = re.sub(r"\b(\d{3,5})((?:[\s.-]\d{2,5}){1,3})\b",
               lambda m: ", ".join(" ".join(numero(c) for c in g) for g in re.split(r"[\s.-]", m.group(0)) if g)
               if len(re.sub(r"\D", "", m.group(0))) >= 8 else m.group(0), t)
    # numeros com milhar e decimal: 1.200,50 / 3,5
    t = re.sub(r"\b\d{1,3}(?:\.\d{3})+(?:,\d+)?\b|\b\d+,\d+\b", lambda m: _decimal(m.group(0)), t)
    # inteiros restantes
    t = re.sub(r"\b\d+\b", lambda m: numero(m.group(0)) if len(m.group(0)) <= 12 else " ".join(numero(c) for c in m.group(0)), t)
    # siglas: soletra as impronunciaveis (INSS, CNH, UFRJ); mantem ONU, PIX...
    def _sigla(m):
        s = m.group(0)
        if s in _PRONUNCIAVEIS:
            return s.capitalize()
        if re.search(r"[BCDFGHJKLMNPQRSTVWXZ]{2}", s) or len(s) <= 2 or not re.search(r"[AEIOU]", s):
            return _soletrar(s)
        return s.capitalize()
    t = re.sub(r"\b[A-Z]{2,6}\b", _sigla, t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" ([,.!?;:])", r"\1", t)
    return t.strip()


if __name__ == "__main__":
    for x in ["O ingresso custa R$ 45,90 na bilheteria.", "A reunião começa às 14h30 em ponto.", "O prazo termina em 10/11/2026.",
              "A bateria está com 75% de carga.", "O INSS e a CNH são siglas comuns no Brasil.", "O Dr. Silva e a Sra. Costa chegaram cedo.",
              "Ele chegou em 1º lugar e ela em 2ª.", "Ligue para 0800 123 4567 agora mesmo.", "Que dia lindo 😀 vamos sair!",
              "Eu tenho 3 gatos, 12 livros e 250 discos.", "A festa vai ser em 2027, no dia 15 de março.", "Custa R$ 1.250,00 e pesa 3,5 kg.",
              "A ONU e o PIX.", "Às 13h e às 9:05."]:
        print(x, "->", preparar(x))
