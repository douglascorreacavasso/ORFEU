# -*- coding: utf-8 -*-
"""
tags_musicais.py — DICIONARIO DE COMANDOS (meta-tags) estilo Suno.

Compila o vocabulario de tags que a IA de musica entende (estrutura, dinamica,
solos, entrega vocal, efeitos de estudio, harmonia, SFX, locucao de anuncio...),
no MESMO padrao do Suno, com EXTRAS proprios do ORFEU (musica brasileira, mais
SFX, mais estilos vocais). Cada tag tem categoria + descricao + exemplo.

Usos:
  - CATALOGO: mostrar/ler os comandos na tela (aba Compositor -> "Comandos").
  - reconhecer(texto): acha as tags usadas numa letra/texto (pra validar e pro
    sistema de aprendizado saber quais tecnicas a musica usa).
  - procurar(q): busca por nome/descricao.
"""
import re

# Cada item: (tag, descricao, exemplo)
CATEGORIAS = [
    ("Estrutura da música", "A espinha dorsal — separa as partes da letra.", [
        ("[Intro]", "Introdução instrumental ou clima inicial.", "[Soft Piano Intro]"),
        ("[Verse]", "Verso/estrofe — baixa a energia pra focar na narrativa.", "[Verse]"),
        ("[Pre-Chorus]", "Pré-refrão — constrói tensão antes do refrão.", "[Pre-Chorus]"),
        ("[Chorus]", "Refrão — momento de maior energia e gancho central.", "[Chorus]"),
        ("[Post-Chorus]", "Pós-refrão — gancho instrumental/vocal após o refrão.", "[Post-Chorus]"),
        ("[Hook]", "O gancho principal, a parte mais grudenta.", "[Hook]"),
        ("[Refrain]", "Refrão curto repetido, mais simples que o Chorus.", "[Refrain]"),
        ("[Bridge]", "Ponte — muda ritmo/tom/vibe antes do refrão final.", "[Bridge]"),
        ("[Vamp]", "Repetição de um trecho curto pra criar embalo.", "[Vamp]"),
        ("[Coda]", "Trecho final que encerra a música.", "[Coda]"),
        ("[Outro]", "Final — desacelera e encerra a faixa.", "[Outro]"),
        ("[False Ending]", "Falso final — a música 'acaba' e volta.", "[False Ending]"),
    ]),
    ("Transições & energia", "Como o ritmo e a intensidade se comportam.", [
        ("[Build]", "Aumenta gradualmente velocidade/volume/intensidade.", "[Build]"),
        ("[Crescendo]", "Crescimento contínuo de intensidade.", "[Crescendo]"),
        ("[Drop]", "Liberação súbita de energia (após um Build).", "[Drop]"),
        ("[Bass Drop]", "Destaque e peso nos graves.", "[Bass Drop]"),
        ("[Breakdown]", "Reduz drasticamente a densidade (poucos instrumentos + voz).", "[Breakdown]"),
        ("[Pause]", "Pausa abrupta de 1-2s no instrumental pra impacto.", "[Pause]"),
        ("[Stop]", "Parada seca do instrumental.", "[Stop]"),
        ("[Key Change]", "Muda a tonalidade pra dar novo fôlego.", "[Key Change]"),
        ("[Tempo Up]", "Acelera o andamento.", "[Tempo Up]"),
        ("[Half-Time]", "Metade do tempo — pesado e arrastado.", "[Half-Time]"),
        ("[Double-Time]", "Dobra o tempo — corrido e intenso.", "[Double-Time]"),
    ]),
    ("Solos & espaço instrumental", "Linhas isoladas (sem texto abaixo) pros instrumentos brilharem.", [
        ("[Instrumental Interlude]", "Pausa musical completa, sem vocal.", "[Instrumental Interlude]"),
        ("[Guitar Solo]", "Solo de guitarra técnico ou melódico.", "[Guitar Solo | fast, neoclassical]"),
        ("[Piano Solo]", "Solo de piano.", "[Piano Solo | emotional]"),
        ("[Sax Solo]", "Solo de saxofone.", "[Sax Solo | smooth jazz]"),
        ("[Violin Solo]", "Solo de violino.", "[Violin Solo]"),
        ("[Flute Solo]", "Solo de flauta.", "[Flute Solo]"),
        ("[Accordion Solo]", "Solo de sanfona (forró/sertanejo).", "[Accordion Solo]"),
        ("[Drum Roll]", "Rufar de tambores em destaque.", "[Drum Roll]"),
        ("[Drum Break]", "Quebra só de bateria/percussão.", "[Drum Break]"),
        ("[Percussion Break]", "Quebra de percussão (samba/pagode).", "[Percussion Break]"),
    ]),
    ("Entrega vocal & efeitos", "Muda o comportamento do cantor ou adiciona vozes.", [
        ("[Spoken]", "Voz falada, estilo narração.", "[Spoken]"),
        ("[Whisper]", "Sussurra a linha abaixo.", "[Whisper]"),
        ("[A Cappella]", "Isola a voz, sem instrumentos.", "[A Cappella]"),
        ("[Background Vocals]", "Vozes de fundo.", "[Background Vocals]"),
        ("[Harmony]", "Harmonia vocal com o cantor principal.", "[Harmony]"),
        ("[Call and Response]", "Pergunta e resposta entre duas vozes.", "[Call and Response]"),
        ("[Duet]", "Alterna duas vozes diferentes (ex.: homem/mulher).", "[Duet]"),
        ("[Choir]", "Coro de várias vozes.", "[Choir]"),
        ("[Gospel Choir]", "Coro gospel no refrão.", "[Gospel Choir]"),
        ("[Fade Out]", "Voz e música somem gradualmente.", "[Fade Out]"),
    ]),
    ("Timbre vocal", "Textura emocional e tipo do cantor.", [
        ("[Vulnerable Vocals]", "Voz trêmula, emotiva e crua.", "[Vulnerable Vocals]"),
        ("[Raspy Vocals]", "Voz rouca e rasgada (rock/blues).", "[Raspy Vocals]"),
        ("[Ethereal Vocals]", "Voz angelical, flutuante, com eco.", "[Ethereal Vocals]"),
        ("[Powerful Vocals]", "Voz potente e cheia.", "[Powerful Vocals]"),
        ("[Soft Vocals]", "Voz suave e intimista.", "[Soft Vocals]"),
        ("[Auto-Tune]", "Voz com afinação eletrônica marcada.", "[Auto-Tune]"),
    ]),
    ("Efeitos de estúdio (produção)", "Muda a fidelidade/som, simula estúdio ou equipamento.", [
        ("[Dry Vocal]", "Voz limpa, sem reverb/eco, 'na sua cara'.", "[Dry Vocal]"),
        ("[Reverb-heavy]", "Muito eco e ambiência.", "[Reverb-heavy]"),
        ("[Echo]", "Eco na voz/instrumentos.", "[Echo]"),
        ("[Distortion]", "Distorção (ótimo pra rock/metal).", "[Distortion]"),
        ("[Lo-Fi Effect]", "Som de rádio antigo/fone ruim.", "[Lo-Fi Effect]"),
        ("[Radio Static]", "Chiado de rádio.", "[Radio Static]"),
        ("[Record Scratching Noise]", "Agulha arranhando o vinil.", "[Record Scratching Noise]"),
        ("[Telephone Effect]", "Voz como se fosse no telefone.", "[Telephone Effect]"),
    ]),
    ("Dinâmica clássica", "Força física com que os instrumentos são tocados.", [
        ("[Pianissimo]", "Extremamente silencioso e calmo.", "[Pianissimo]"),
        ("[Soft]", "Seção suave.", "[Soft]"),
        ("[Fortissimo]", "Explosivo, máxima energia.", "[Fortissimo]"),
        ("[Loud]", "Seção barulhenta e forte.", "[Loud]"),
        ("[Staccato]", "Notas cortadas e rápidas.", "[Staccato]"),
        ("[Legato]", "Notas fluidas, conectadas e suaves.", "[Legato]"),
    ]),
    ("Harmonia & teoria (avançado)", "Dita o humor e a progressão de acordes.", [
        ("[Major Harmony]", "Melodia alegre, aberta e brilhante.", "[Major Harmony]"),
        ("[Minor Harmony]", "Melodia triste, sombria, melancólica.", "[Minor Harmony]"),
        ("[Dissonant Harmony]", "Tensão, acordes que conflitam (suspense/jazz).", "[Dissonant Harmony]"),
        ("[Jazz Harmony]", "Acordes complexos com sétimas e nonas.", "[Jazz Harmony]"),
        ("[Modal]", "Escalas modais (dórico, frígio...).", "[Modal]"),
    ]),
    ("SFX (efeitos sonoros — ótimos p/ anúncios)", "Sons que captam atenção nos primeiros segundos.", [
        ("[Sound Effect: SFX]", "Comando genérico pra injetar um som de estúdio.", "[Sound Effect: SFX]"),
        ("[SFX: Vinyl Crackle]", "Vinil antigo arranhando.", "[SFX: Vinyl Crackle]"),
        ("[SFX: Camera Shutter]", "Clique de câmera (moda/turismo).", "[SFX: Camera Shutter]"),
        ("[SFX: City Ambience]", "Cidade, trânsito, passos.", "[SFX: City Ambience]"),
        ("[SFX: Cash Register Chime]", "Caixa registradora/moedas (promoções).", "[SFX: Cash Register Chime]"),
        ("[SFX: Record Scratch]", "Parada abrupta de agulha.", "[SFX: Record Scratch]"),
        ("[SFX: Applause]", "Aplausos.", "[SFX: Applause]"),
        ("[SFX: Crowd Cheer]", "Multidão comemorando.", "[SFX: Crowd Cheer]"),
        ("[SFX: Rain]", "Chuva.", "[SFX: Rain]"),
        ("[SFX: Thunder]", "Trovão.", "[SFX: Thunder]"),
        ("[SFX: Whoosh]", "Passagem/transição sonora.", "[SFX: Whoosh]"),
        ("[SFX: Riser]", "Subida de tensão antes do drop.", "[SFX: Riser]"),
        ("[SFX: Notification]", "Som de notificação (app/varejo).", "[SFX: Notification]"),
    ]),
    ("Locução comercial (voiceover)", "Voz de locutor de rádio/TV em vez de cantor.", [
        ("[Voiceover: Deep Male Voice]", "Locutor masculino, voz grave e comercial.", "[Voiceover: Deep Male Voice]"),
        ("[Voiceover: Upbeat Female Voice]", "Locução feminina animada (varejo).", "[Voiceover: Upbeat Female Voice]"),
        ("[Voiceover: Corporate Narrative]", "Tom sóbrio e profissional (institucional).", "[Voiceover: Corporate Narrative]"),
        ("[Commercial Intro]", "Melodia curta e chiclete de comercial.", "[Commercial Intro]"),
        ("[Radio Promo Style]", "Fundo energético + entrega falada e direta.", "[Radio Promo Style]"),
    ]),
    ("Psicologia de áudio (conversão)", "Guiam a atenção do ouvinte/cliente.", [
        ("[Attention Grabber Instrument]", "Acorde chamativo no 1º segundo pra prender.", "[Attention Grabber Instrument]"),
        ("[Whisper-soft Call to Action]", "Sussurra o site/marca no final (intimidade).", "[Whisper-soft Call to Action]"),
        ("[Anthemic Lift]", "Sensação de vitória antes do nome do produto.", "[Anthemic Lift]"),
        ("[Silent Interlude]", "Zera o instrumental por alguns segundos (seriedade).", "[Silent Interlude]"),
        ("[Dead Air]", "Silêncio total antes do refrão estourar.", "[Dead Air]"),
    ]),
    ("Estilos brasileiros (extra ORFEU)", "Tags próprias pra ritmos e instrumentos do Brasil.", [
        ("[Samba Groove]", "Levada de samba com cavaco e pandeiro.", "[Samba Groove]"),
        ("[Pagode]", "Pagode romântico/animado.", "[Pagode]"),
        ("[Forró Pé de Serra]", "Forró com sanfona, zabumba e triângulo.", "[Forró Pé de Serra]"),
        ("[Sertanejo Duet]", "Dupla sertaneja cantando junto.", "[Sertanejo Duet]"),
        ("[Funk Beat]", "Batida de funk (tamborzão).", "[Funk Beat]"),
        ("[Bossa Nova]", "Violão suave, voz intimista.", "[Bossa Nova]"),
        ("[MPB]", "Música popular brasileira, arranjo sofisticado.", "[MPB]"),
        ("[Axé Energy]", "Axé animado, percussão baiana.", "[Axé Energy]"),
        ("[Cavaco Solo]", "Solo de cavaquinho.", "[Cavaco Solo]"),
        ("[Pandeiro Break]", "Quebra de pandeiro.", "[Pandeiro Break]"),
    ]),
]

# Símbolos de TEXTO (não são tags entre colchetes, mas mudam o comportamento).
SIMBOLOS = [
    ("(texto entre parênteses)", "Vira eco / backing vocal / ad-lib de fundo.",
     "Eu não vou voltar (nunca mais)"),
    ("[Tag] com linhas em branco abaixo", "Estende a seção instrumental daquela tag.",
     "[Guitar Solo]\\n\\n\\n"),
    ("| (barra) ou vírgula dentro da tag", "Encadeia comandos (combo) na mesma tag.",
     "[Chorus | anthemic, layered vocals, energy lift]"),
]

# Exemplos de COMBOS (encadeamento — o truque dos produtores).
COMBOS = [
    "[Chorus | anthemic, layered vocals, energy lift]",
    "[Verse | minimal instrumentation, intimate vocal]",
    "[Guitar Solo | fast, neoclassical, high distortion]",
    "[Intro | ambient | minimal]",
    "[Bridge | half-time, emotional, strings]",
    "[Drop | heavy bass, crowd cheer]",
]

# Modelo pronto de anúncio de 30s.
MODELO_ANUNCIO = """[Intro | SFX: Cash Register Chime, Upbeat acoustic guitar]

[Voiceover | Energetic, Enthusiastic]
Cansado de perder tempo com ferramentas complicadas?

[Pre-Chorus | Build-up, Snaps]
Chegou a hora de mudar o seu negócio hoje mesmo...

[Chorus | Anthemic, High energy, Jingle style]
NOME DA SUA MARCA! O futuro está aqui!
NOME DA SUA MARCA! Feito para você evoluir!

[Outro | Fade out | SFX: Camera Shutter]
Acesse nosso site e garanta seu desconto."""


def _todas():
    """Lista plana de todas as tags (tag, categoria, descricao, exemplo)."""
    out = []
    for cat, _desc, itens in CATEGORIAS:
        for tag, d, ex in itens:
            out.append({"tag": tag, "categoria": cat, "descricao": d, "exemplo": ex})
    return out


def catalogo():
    """Estrutura completa pra UI: categorias + símbolos + combos + modelo."""
    return {
        "categorias": [
            {"nome": cat, "resumo": desc,
             "tags": [{"tag": t, "descricao": d, "exemplo": ex} for (t, d, ex) in itens]}
            for (cat, desc, itens) in CATEGORIAS
        ],
        "simbolos": [{"simbolo": s, "descricao": d, "exemplo": ex} for (s, d, ex) in SIMBOLOS],
        "combos": COMBOS,
        "modelo_anuncio": MODELO_ANUNCIO,
        "total": len(_todas()),
    }


_RE_TAG = re.compile(r"\[([^\[\]]+)\]")

# 10/11/2026 (auditoria): tags em portugues eram "desconhecidas" e iam cruas
# para o motor (que so entende as inglesas). Agora sao traduzidas.
TAGS_PT = {
    "intro": "Intro", "introducao": "Intro", "abertura": "Intro",
    "verso": "Verse", "estrofe": "Verse", "pre-refrao": "Pre-Chorus", "pre refrao": "Pre-Chorus",
    "refrao": "Chorus", "coro": "Chorus", "ponte": "Bridge", "final": "Outro",
    "encerramento": "Outro", "fim": "Outro", "solo de guitarra": "Guitar Solo",
    "solo de piano": "Piano Solo", "pausa": "Break", "quebra": "Break", "gancho": "Hook",
    "falado": "Spoken Word", "fala": "Spoken Word", "sussurro": "Whisper", "grito": "Shout",
}


def _sem_acento_tag(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def traduzir_tags(texto):
    """Troca [Refrão]/[Verso]/[Ponte]... pelas tags inglesas que o motor entende
    e padroniza [verse] -> [Verse], [ Intro ] -> [Intro]."""
    if not texto:
        return texto
    canon = {}
    for it in _todas():
        b = it["tag"].strip("[]").split("|")[0].split(":")[0].strip()
        canon[b.lower()] = b

    def acha(chave):
        return canon.get(chave) or TAGS_PT.get(_sem_acento_tag(chave))

    def troca(m):
        interno = m.group(1).strip()
        partes = interno.split("|", 1)
        base = partes[0].split(":")[0].strip()
        resto = interno[len(base):]
        chave = base.lower()
        novo = acha(chave)
        if not novo:
            mm = re.match(r"^(.*?)\s*(\d+)$", chave)   # "Refrão 2", "Verso 1"
            if mm and acha(mm.group(1)):
                novo = acha(mm.group(1)) + " " + mm.group(2)
        if not novo:
            return m.group(0)
        return "[{}{}]".format(novo, resto)
    return _RE_TAG.sub(troca, texto)


def reconhecer(texto):
    """Acha as tags usadas num texto/letra. Casa pelo nome-base da tag (antes do
    '|' ou ':'), entao pega combos e variacoes tambem. Retorna:
      {conhecidas:[...], desconhecidas:[...], parenteses:int}."""
    if not texto:
        return {"conhecidas": [], "desconhecidas": [], "parenteses": 0}
    base_conhecidas = {}
    for it in _todas():
        base = it["tag"].strip("[]").split("|")[0].split(":")[0].strip().lower()
        base_conhecidas[base] = it["tag"]
    conhecidas, desconhecidas = [], []
    for m in _RE_TAG.finditer(traduzir_tags(texto)):
        interno = m.group(1).strip()
        base = interno.split("|")[0].split(":")[0].strip().lower()
        base = re.sub(r"\s+\d+$", "", base)   # [Verse 2] = [Verse]
        if base in base_conhecidas:
            conhecidas.append("[{}]".format(interno))
        else:
            desconhecidas.append("[{}]".format(interno))
    # (parenteses) = backing vocals / ad-libs
    parenteses = len(re.findall(r"\([^()]+\)", texto))
    # dedup mantendo ordem
    def _dedup(xs):
        seen, r = set(), []
        for x in xs:
            if x not in seen:
                seen.add(x); r.append(x)
        return r
    return {"conhecidas": _dedup(conhecidas), "desconhecidas": _dedup(desconhecidas),
            "parenteses": parenteses}


def procurar(q):
    """Busca tags por nome ou descricao."""
    q = (q or "").strip().lower()
    if not q:
        return _todas()
    return [it for it in _todas()
            if q in it["tag"].lower() or q in it["descricao"].lower()
            or q in it["categoria"].lower()]
