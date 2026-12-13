# -*- coding: utf-8 -*-
"""
aprender_biblioteca.py - o Orfeu aprende com as BIBLIOTECAS LIVRES (16/11/2026).

Bibliotecas em E:\\ORFEU_TRABALHO\\BIBLIOTECA_LIVRE (licencas no LICENCAS.md de la):
  groove   - Groove MIDI (Google Magenta, CC BY 4.0): bateristas de verdade por estilo.
             -> aprende a grade de bateria de cada estilo e confere as regras do catalogo.
  vocalset - VocalSet (CC BY 4.0): 20 cantores, 17 tecnicas vocais.
             -> aprende a "impressao" acustica de cada tecnica (prototipos no grafo)
                e mede o acerto em cantores que NAO entraram no aprendizado.
  nsynth   - NSynth (CC BY 4.0): notas isoladas de 11 familias de instrumentos.
             -> prototipo de timbre por familia, acerto medido no conjunto de teste.
  fma      - Free Music Archive (licencas Creative Commons por faixa): trechos por genero.
             -> mede BPM e brilho por genero e confere as faixas do catalogo.

Nada de modelo baixado: so medidas (numpy/librosa) e prototipos guardados no grafo.
Uso: python aprender_biblioteca.py groove|vocalset|nsynth|fma
"""
import os
import sys
import csv
import json
import glob
import struct
import collections

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
BIB = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\BIBLIOTECA_LIVRE"
SAIDA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE\saida"


# =============================================================================== MIDI (leitor proprio, sem pacote)
def ler_midi(caminho):
    """Devolve (ticks_por_seminima, [(tick_absoluto, nota, velocidade)]) dos note-on."""
    d = open(caminho, "rb").read()
    if d[:4] != b"MThd":
        raise ValueError("nao e MIDI")
    _, ntr, div = struct.unpack(">HHH", d[8:14])
    pos, notas = 14, []

    def vlq(p):
        v = 0
        while True:
            b = d[p]
            p += 1
            v = (v << 7) | (b & 0x7F)
            if not b & 0x80:
                return v, p
    for _ in range(ntr):
        assert d[pos:pos + 4] == b"MTrk"
        tam = struct.unpack(">I", d[pos + 4:pos + 8])[0]
        p, fim, t, status = pos + 8, pos + 8 + tam, 0, 0
        while p < fim:
            dt, p = vlq(p)
            t += dt
            b = d[p]
            if b & 0x80:
                status = b
                p += 1
            if status == 0xFF:
                p += 1
                ln, p = vlq(p)
                p += ln
            elif status in (0xF0, 0xF7):
                ln, p = vlq(p)
                p += ln
            else:
                tipo = status & 0xF0
                if tipo in (0xC0, 0xD0):
                    p += 1
                else:
                    a, v = d[p], d[p + 1]
                    p += 2
                    if tipo == 0x90 and v > 0:
                        notas.append((t, a, v))
        pos = fim
    return div, sorted(notas)


PECAS_GM = {"bumbo": (35, 36), "caixa": (37, 38, 40), "chimbal": (42, 44, 46, 22, 26), "prato_conducao": (51, 53, 59)}


def grade_da_musica(caminho, compasso_passos=16):
    """Probabilidade de batida em cada semicolcheia do compasso, por peca."""
    div, notas = ler_midi(caminho)
    passo = div / 4.0
    cont = {p: np.zeros(compasso_passos) for p in PECAS_GM}
    if not notas:
        return cont, 0
    ultimo = notas[-1][0]
    ncomp = int(ultimo // (passo * compasso_passos)) + 1
    for t, nota, vel in notas:
        q = int(round(t / passo))
        for peca, nn in PECAS_GM.items():
            if nota in nn:
                cont[peca][q % compasso_passos] += 1
    return {p: np.minimum(1.0, c / max(1, ncomp)) for p, c in cont.items()}, ncomp


def grade_texto(prob):
    return "".join("x" if v >= 0.5 else ("g" if v >= 0.2 else ".") for v in prob)


def parecido(hip, apr):
    """F1 das batidas fortes ('x'/'X'/'o') entre a hipotese e o aprendido (mesmo tamanho)."""
    a = {i for i, ch in enumerate(hip) if ch in "xXo"}
    b = {i for i, ch in enumerate(apr) if ch in "xXo"}
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    tp = len(a & b)
    return round(2 * tp / (len(a) + len(b)), 3)


ESTILO_GROOVE = {"rock": "rock", "hiphop": "boom_bap", "funk": "funk", "punk": "punk", "jazz": "jazz_swing", "jazz/swing": "jazz_swing",
                 "latin/brazilian-baiao": "baiao", "latin/samba": "samba", "latin/brazilian-samba": "samba", "latin/brazilian-sambareggae": "samba_reggae", "soul": "soul",
                 "soul/motown": "motown", "country": "country", "reggae": "reggae", "gospel": "gospel_negro", "afrobeat": "afrobeat",
                 "pop": "pop", "pop/soft": "balada_pop", "dance/disco": "disco", "jazz/fusion": "fusion", "rock/indie": "indie_rock"}
EQUIV = {"bumbo": ("bumbo", "zabumba_grave", "surdo", "surdo_2", "bumbo_808", "tamborzao", "surdo_fundo"),
         "caixa": ("caixa", "aro_caixa", "palma", "caixa_palma", "aro_clave", "zabumba_bacalhau"),
         "chimbal": ("chimbal", "triangulo", "prato_condução", "shaker", "pandeiro")}


def _comparar(h, g):
    """h: hipotese (8 ou 16); g: grade de um arquivo (8 ou 16)."""
    if len(h) == len(g):
        return parecido(h, g)
    if len(h) == 8 and len(g) == 16:
        return max(parecido(h, g[:8]), parecido(h, g[8:]))
    if len(h) == 16 and len(g) == 8:
        return parecido(h, g + g)
    return None


def groove(log=print):
    """Para cada estilo: (1) a grade de cada gravacao (batida onde o baterista toca em >= metade
    dos compassos); (2) a grade APRENDIDA = passos tocados pela maioria das gravacoes;
    (3) CONCORDANCIA = % de gravacoes que batem com a regra do catalogo (semelhanca >= 0,6)."""
    import estilos_grafo as E
    info = os.path.join(BIB, "groove", "groove", "info.csv")
    raiz = os.path.dirname(info)
    por_estilo = collections.defaultdict(list)
    for r in csv.DictReader(open(info, encoding="utf-8")):
        if r["beat_type"] != "beat" or r["time_signature"] not in ("4-4", "2-4"):
            continue
        est = r["style"]
        alvo = ESTILO_GROOVE.get(est)
        pref, _, resto = est.partition("/")
        if not alvo and pref not in ("latin", "afrocuban", "neworleans") and not any(k in resto for k in ("halftime", "shuffle", "fast", "purdie")):
            alvo = ESTILO_GROOVE.get(pref)       # "funk/groove3" -> funk; "rock/halftime" fica de fora (outra sensacao)
        if alvo:
            por_estilo[alvo].append((os.path.join(raiz, r["midi_filename"]), float(r["bpm"]), 16 if r["time_signature"] == "4-4" else 8))
    relatorio = []
    for alvo, arqs in sorted(por_estilo.items()):
        grades = []                                   # [{peca: '16 chars'}]
        for cam, bpm, passos in arqs:
            try:
                gr, nc = grade_da_musica(cam, passos)
            except Exception as e:
                log("falhou", cam, e)
                continue
            if nc >= 2:
                grades.append({p: "".join("x" if v >= 0.5 else "." for v in gr[p]) for p in gr})
        if not grades:
            continue
        aprendida = {}
        for p in PECAS_GM:
            mesmos = [g[p] for g in grades if len(g[p]) == len(grades[0][p])]
            freq = np.mean([[c == "x" for c in g] for g in mesmos], axis=0)
            aprendida[p] = "".join("x" if f >= 0.5 else ("g" if f >= 0.25 else ".") for f in freq)
        bpms = np.array([b for _, b, _ in arqs])
        regra = E.regras(alvo) or {}
        hip = regra.get("bateria", {})
        concord = {}
        for peca, nomes in EQUIV.items():
            nome = next((n for n in nomes if n in hip), None)
            if not nome:
                continue
            fonte = "prato_conducao" if "prato" in nome else peca
            vals = [_comparar(hip[nome], g[fonte]) for g in grades]
            vals = [v for v in vals if v is not None]
            if vals:
                concord[nome] = round(sum(v >= 0.6 for v in vals) / len(vals), 3)
        faixa = regra.get("bpm", [0, 999])
        med = float(np.median(bpms))
        bpm_ok = faixa[0] <= med <= faixa[1] or faixa[0] <= med * 2 <= faixa[1] or faixa[0] <= med / 2 <= faixa[1]
        media = round(float(np.mean(list(concord.values()))), 3) if concord else None
        confirma = None if media is None or len(grades) < 5 else (media >= 0.5)
        detalhe = {"gravacoes": len(grades), "bpm_mediano_baterista": med, "bpm_hipotese": faixa, "bpm_dentro": bpm_ok,
                   "concordancia_por_peca": concord, "concordancia_media": media, "aprendida": aprendida}
        E.evidencia(alvo, "Groove MIDI (bateristas reais, CC BY 4.0)", "grade de bateria e BPM", confirma, detalhe,
                    grade_aprendida={"bumbo": aprendida["bumbo"], "caixa": aprendida["caixa"], "chimbal": aprendida["chimbal"]} if len(grades) >= 5 else None)
        relatorio.append({"estilo": alvo, **detalhe})
        log(f"{alvo:13s} n={len(grades):3d} bpm~{med:4.0f} hip={faixa} ok={bpm_ok} concord={concord} | bumbo {aprendida['bumbo']} caixa {aprendida['caixa']} chimbal {aprendida['chimbal']}")
    os.makedirs(SAIDA, exist_ok=True)
    json.dump(relatorio, open(os.path.join(SAIDA, "groove_estilos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return relatorio


# =============================================================================== medidas de som (sem modelo)
NOMES_MEDIDAS = (["mfcc%d" % i for i in range(13)] + ["dmfcc%d" % i for i in range(13)] +
                 ["centroide", "planura", "rolloff", "zcr", "harmonico", "energia_var", "energia_arco",
                  "f0_mediana", "f0_baixa", "vozeado", "vib_taxa", "vib_extensao", "vib_forca", "jitter", "f0_desvio", "salto_f0", "ataque"])


def medir(y, sr):
    """Vetor de medidas acusticas de um trecho (o mesmo para voz e instrumentos)."""
    import librosa
    import scipy.signal as ss
    y = y.astype(np.float32)
    if len(y) < sr // 4:
        y = np.pad(y, (0, sr // 4 - len(y)))
    mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=256)
    cen = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=256)[0]
    pla = librosa.feature.spectral_flatness(y=y, hop_length=256)[0]
    rol = librosa.feature.spectral_rolloff(y=y, sr=sr, hop_length=256)[0]
    zcr = librosa.feature.zero_crossing_rate(y, hop_length=256)[0]
    rms = librosa.feature.rms(y=y, hop_length=256)[0]
    h, p = librosa.effects.hpss(y)
    harm = float(np.sum(h ** 2) / (np.sum(h ** 2) + np.sum(p ** 2) + 1e-9))
    rn = rms / (rms.max() + 1e-9)
    t = np.linspace(-1, 1, len(rn))
    arco = float(np.corrcoef(rn, 1 - t ** 2)[0, 1]) if len(rn) > 3 and rn.std() > 0 else 0.0     # cresce e decresce (messa di voce)
    ataque = float(np.argmax(rn >= 0.9) * 256 / sr) if rn.max() > 0 else 0.0
    f0 = librosa.yin(y, fmin=50, fmax=1500, sr=sr, frame_length=2048, hop_length=256)
    voz = (rms[:len(f0)] > 0.1 * rms.max()) & (pla[:len(f0)] < 0.3)
    fv = f0[voz] if voz.any() else f0
    cents = 1200 * np.log2(np.maximum(fv, 1) / 55.0)
    vib_taxa = vib_ext = vib_forca = jitter = desvio = salto = 0.0
    if len(cents) > 24:
        base = ss.medfilt(cents, 31 if len(cents) > 31 else (len(cents) // 2) * 2 - 1)
        osc = cents - base
        fr = sr / 256.0
        esp = np.abs(np.fft.rfft(osc * np.hanning(len(osc))))
        freqs = np.fft.rfftfreq(len(osc), 1 / fr)
        banda = (freqs >= 3.5) & (freqs <= 9)
        if banda.any():
            k = np.argmax(esp * banda)
            vib_taxa = float(freqs[k])
            vib_forca = float(esp[k] / (esp[(freqs > 0.5) & (freqs < 20)].sum() + 1e-9))
        vib_ext = float(np.percentile(np.abs(osc), 90) / 100.0)       # em semitons
        jitter = float(np.median(np.abs(np.diff(cents))) / 100.0)
        desvio = float(np.std(cents) / 100.0)
        salto = float(np.percentile(np.abs(np.diff(base)), 95) / 100.0)
    vet = np.concatenate([mf.mean(1), np.abs(np.diff(mf, axis=1)).mean(1),
                          [cen.mean() / 1000, pla.mean(), rol.mean() / 1000, zcr.mean(), harm, float(rms.std() / (rms.mean() + 1e-9)), arco,
                           float(np.median(fv)) / 100, float(np.mean(fv < 80)), float(voz.mean()), vib_taxa, vib_ext, vib_forca, jitter, desvio,
                           salto, ataque]])
    return np.nan_to_num(vet.astype(np.float64))


# =============================================================================== prototipos (o "aprender" fica no grafo)
def _kmeans(X, k, iters=30, sem=0):
    rng = np.random.default_rng(sem)
    k = min(k, len(X))
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(iters):
        lab = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (lab == j).any():
                C[j] = X[lab == j].mean(0)
    return C


def aprender_prototipos(X, y, k=4):
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Z = (X - mu) / sd
    protos = {}
    for c in sorted(set(y)):
        protos[c] = _kmeans(Z[np.array(y) == c], k).tolist()
    return {"media": mu.tolist(), "desvio": sd.tolist(), "prototipos": protos}


def classificar(modelo, X):
    mu, sd = np.array(modelo["media"]), np.array(modelo["desvio"])
    Z = (np.atleast_2d(X) - mu) / sd
    nomes, P = [], []
    for c, ps in modelo["prototipos"].items():
        for p in ps:
            nomes.append(c)
            P.append(p)
    P = np.array(P)
    d = ((Z[:, None, :] - P[None]) ** 2).sum(-1)
    return [nomes[i] for i in np.argmin(d, 1)]


def gravar_prototipos(nome, modelo, classes_para_nos, acerto, fonte, camada, log=print):
    """Cada classe vira um no 'padrao' com os prototipos nos fatos; a regua (media/desvio) num no 'variavel'.
    Ligado ao conceito do catalogo (tecnica vocal / instrumento) por 'exemplo_de'."""
    import estilos_grafo as E
    g, slug = E._gep()
    with g.lote():
        regua = g.no(f"regua_{nome}", f"regua de medidas de {nome} ({len(NOMES_MEDIDAS)} medidas)", tipo="procedimento", camada=camada,
                     origem="uso_programa", fatos={"medidas": NOMES_MEDIDAS, "media": modelo["media"], "desvio": modelo["desvio"], "fonte": fonte})
        g.con.execute("UPDATE gep_nos SET fatos=? WHERE id=?", (json.dumps({"medidas": NOMES_MEDIDAS, "media": modelo["media"],
                      "desvio": modelo["desvio"], "fonte": fonte, "acerto_fora_do_treino": acerto}, ensure_ascii=False), regua))
        for c, ps in modelo["prototipos"].items():
            fat = {"prototipos": ps, "fonte": fonte, "acerto_classe": acerto.get("por_classe", {}).get(c)}
            n = g.no(f"prototipo_{nome}_{slug(c)}", f"{nome}: {c} (impressao acustica aprendida de {fonte})", tipo="padrao", camada=camada,
                     origem="uso_programa", fatos=fat)
            g.con.execute("UPDATE gep_nos SET fatos=? WHERE id=?", (json.dumps(fat, ensure_ascii=False), n))
            g.aresta(n, regua, "usa", 1.0, origem="uso_programa")
            alvo = classes_para_nos.get(c)
            if alvo and g.con.execute("SELECT 1 FROM gep_nos WHERE id=?", (alvo,)).fetchone():
                g.aresta(n, alvo, "exemplo_de", 1.0, origem="uso_programa")
    g.fechar()


def _ler(cam, sr, seg):
    import librosa
    y, _ = librosa.load(cam, sr=sr, mono=True, duration=seg)
    return y


def _medir_lista(itens, sr, seg, log, rotulo):
    X, Y, G = [], [], []
    for i, (cam, classe, grupo) in enumerate(itens):
        try:
            X.append(medir(_ler(cam, sr, seg), sr))
            Y.append(classe)
            G.append(grupo)
        except Exception as e:
            log("falhou", cam, e)
        if i % 200 == 0:
            log(f"{rotulo}: {i}/{len(itens)}")
    return np.array(X), Y, G


def _avaliar(modelo, X, Y):
    pred = classificar(modelo, X)
    ok = [p == y for p, y in zip(pred, Y)]
    por = {}
    for c in sorted(set(Y)):
        idx = [i for i, y in enumerate(Y) if y == c]
        por[c] = round(sum(ok[i] for i in idx) / len(idx), 3)
    conf = collections.Counter((y, p) for p, y in zip(pred, Y) if p != y).most_common(8)
    return {"total": round(sum(ok) / len(ok), 3), "n": len(ok), "por_classe": por, "confusoes": [f"{a}->{b} x{n}" for (a, b), n in conf],
            "acaso": round(1 / len(set(Y)), 3)}


# =============================================================================== VocalSet
TECNICAS_VOCALSET = {"vibrato": "vibrato", "vibrado": "vibrato", "straight": "reta", "breathy": "soprosa", "vocal_fry": "fry", "belt": "belt",
                     "trill": "trilo", "messa": "messa_di_voce", "spoken": "falado", "lip_trill": "lip_trill", "inhaled": "inspirado"}
TESTE_CANTORES = {"f2", "f8", "m3", "m4", "m10"}       # cantores que NAO entram no aprendizado (regua justa)


def vocalset(log=print):
    raiz = os.path.join(BIB, "vocalset")
    itens = []
    for cam in glob.glob(os.path.join(raiz, "**", "*.wav"), recursive=True):
        partes = cam.replace("\\", "/").lower().split("/")
        tec = next((t for t in TECNICAS_VOCALSET if f"/{t}/" in "/".join(partes) + "/"), None)
        cantor = next((("f" if p.startswith("female") else "m") + p.replace("female", "").replace("male", "")
                       for p in partes if p.startswith(("female", "male")) and p.replace("female", "").replace("male", "").isdigit()), None)
        if tec and cantor:
            itens.append((cam, TECNICAS_VOCALSET[tec], cantor))
    log(f"VocalSet: {len(itens)} gravacoes de {len(set(i[2] for i in itens))} cantores")
    X, Y, G = _medir_lista(itens, 22050, 6.0, log, "vocalset")
    tr = [i for i, g in enumerate(G) if g not in TESTE_CANTORES]
    te = [i for i, g in enumerate(G) if g in TESTE_CANTORES]
    modelo = aprender_prototipos(X[tr], [Y[i] for i in tr], k=4)
    res = _avaliar(modelo, X[te], [Y[i] for i in te])
    log("acerto em cantores fora do treino:", res)
    final = aprender_prototipos(X, Y, k=4)               # depois de medido, aprende com todos
    gravar_prototipos("tecnica_vocal", final, {c: "orfeu:tecnica_vocal_" + c for c in set(Y)}, res,
                      "VocalSet (CC BY 4.0, 20 cantores)", "voz", log)
    os.makedirs(SAIDA, exist_ok=True)
    json.dump(res, open(os.path.join(SAIDA, "vocalset_acerto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    np.savez_compressed(os.path.join(SAIDA, "vocalset_medidas.npz"), X=X, Y=np.array(Y), G=np.array(G))
    return res


# =============================================================================== NSynth
def nsynth(log=print):
    raiz = os.path.join(BIB, "nsynth")
    def itens_de(parte, max_por=None):
        js = glob.glob(os.path.join(raiz, f"nsynth-{parte}", "examples.json"))
        if not js:
            return []
        ex = json.load(open(js[0], encoding="utf-8"))
        cont, out = collections.Counter(), []
        for k, v in sorted(ex.items()):
            fam = v["instrument_family_str"]
            if max_por and cont[fam] >= max_por:
                continue
            cont[fam] += 1
            out.append((os.path.join(os.path.dirname(js[0]), "audio", k + ".wav"), fam, v["instrument_str"]))
        return out
    tr_it, te_it = itens_de("valid", 600), itens_de("test")
    log(f"NSynth: treino {len(tr_it)} notas, teste {len(te_it)} notas")
    Xtr, Ytr, _ = _medir_lista(tr_it, 16000, 3.0, log, "nsynth treino")
    Xte, Yte, _ = _medir_lista(te_it, 16000, 3.0, log, "nsynth teste")
    modelo = aprender_prototipos(Xtr, Ytr, k=6)
    res = _avaliar(modelo, Xte, Yte)
    log("acerto em instrumentos do conjunto de teste:", res)
    final = aprender_prototipos(np.vstack([Xtr, Xte]), Ytr + Yte, k=6)
    mapa = {"bass": "baixo", "brass": "sopros", "flute": "sopros", "guitar": "guitarra", "keyboard": "piano", "mallet": None,
            "organ": "piano", "reed": "sopros", "string": "cordas_arco", "synth_lead": "sintetizador", "vocal": None}
    gravar_prototipos("instrumento_familia", final, {c: f"orfeu:instrumento_familia_{m}" for c, m in mapa.items() if m}, res,
                      "NSynth (CC BY 4.0)", "instrumentos", log)
    json.dump(res, open(os.path.join(SAIDA, "nsynth_acerto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


# =============================================================================== VSCO-2 (articulacoes = "como o instrumento se move")
ARTICULACAO = [("pizz", "pizzicato"), ("spic", "spiccato"), ("stac", "staccato"), ("short", "staccato"), ("trem", "tremolo"),
               ("mute", "surdina"), ("susnv", "sustentado_reto"), ("straightm", "sustentado_reto"), ("susvib", "sustentado_vibrato"),
               ("arco vib", "sustentado_vibrato"), ("vibrato", "sustentado_vibrato"), ("vib", "sustentado_vibrato"), ("sus", "sustentado_reto")]
TESTE_INSTR = {"cello section", "tenor trombone", "solo violin"}      # instrumentos que NAO entram no aprendizado


def vsco(log=print):
    raiz = os.path.join(BIB, "vsco2")
    itens = []
    for cam in glob.glob(os.path.join(raiz, "**", "*.wav"), recursive=True):
        partes = cam.replace("\\", "/").split("/")
        pasta, instr = partes[-2].lower(), partes[-3].lower()
        art = next((a for k, a in ARTICULACAO if pasta.startswith(k) or pasta == k), None)
        if art and partes[-4] in ("Strings", "Brass", "Woodwinds"):
            itens.append((cam, art, instr))
    log(f"VSCO-2: {len(itens)} notas com articulacao, {len(set(i[2] for i in itens))} instrumentos")
    X, Y, G = _medir_lista(itens, 22050, 3.0, log, "vsco")
    tr = [i for i, g in enumerate(G) if g not in TESTE_INSTR]
    te = [i for i, g in enumerate(G) if g in TESTE_INSTR]
    modelo = aprender_prototipos(X[tr], [Y[i] for i in tr], k=4)
    res = _avaliar(modelo, X[te], [Y[i] for i in te])
    res["instrumentos_de_teste"] = sorted(TESTE_INSTR)
    log("acerto de articulacao em instrumentos fora do treino:", res)
    final = aprender_prototipos(X, Y, k=4)
    mapa = {"pizzicato": "orfeu:movimento_cordas_arco_pizzicato", "spiccato": "orfeu:movimento_cordas_arco_spiccato",
            "staccato": "orfeu:movimento_sopros_staccato", "tremolo": "orfeu:movimento_cordas_arco_tremolo",
            "surdina": "orfeu:movimento_sopros_surdina", "sustentado_vibrato": "orfeu:movimento_sopros_vibrato",
            "sustentado_reto": "orfeu:movimento_sopros_legato"}
    gravar_prototipos("articulacao", final, mapa, res, "VSCO-2 Community Edition (CC0)", "instrumentos", log)
    json.dump(res, open(os.path.join(SAIDA, "vsco_articulacao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


# =============================================================================== FMA (musicas livres por genero)
def _fma_tabela(caminho):
    """tracks.csv do FMA tem 3 linhas de cabecalho; devolve lista de dicts 'grupo.campo'."""
    linhas = csv.reader(open(caminho, encoding="utf-8"))
    h0, h1, h2 = next(linhas), next(linhas), next(linhas)
    nomes, ult = [], ""
    for a, b in zip(h0, h1):
        ult = a or ult
        nomes.append(f"{ult}.{b}" if b else "track_id")
    for r in linhas:
        yield dict(zip(nomes, r))


def fma(log=print, por_estilo=30):
    """Mede o BPM de trechos reais de cada genero e confere a faixa do catalogo (aceita metade/dobro,
    o erro classico de medir tempo). A faixa so muda quando os exemplos desmentem com folga."""
    import ast
    import librosa
    import estilos_grafo as E
    meta = os.path.join(BIB, "fma", "fma_metadata")
    gen = {r["genre_id"]: r["title"] for r in csv.DictReader(open(os.path.join(meta, "genres.csv"), encoding="utf-8"))}
    mapa = {}
    for gid, titulo in gen.items():
        eid = E.achar(titulo)
        if eid:
            mapa[gid] = eid
    log(f"FMA: {len(mapa)} de {len(gen)} generos ligados a estilos do catalogo")
    audio = os.path.join(BIB, "fma", "fma_small")
    faixas = collections.defaultdict(list)
    for r in _fma_tabela(os.path.join(meta, "tracks.csv")):
        if r.get("set.subset") != "small":
            continue
        try:
            gens = ast.literal_eval(r.get("track.genres_all") or "[]")
        except Exception:
            continue
        tid = int(r["track_id"])
        cam = os.path.join(audio, "%03d" % (tid // 1000), "%06d.mp3" % tid)
        for gid in gens:
            eid = mapa.get(str(gid))
            if eid and len(faixas[eid]) < por_estilo and os.path.exists(cam):
                faixas[eid].append(cam)
    relatorio = []
    for eid, cams in sorted(faixas.items()):
        if len(cams) < 8:
            continue
        bpms = []
        for cam in cams:
            try:
                y, sr = librosa.load(cam, sr=22050, mono=True, duration=30)
                t, _ = librosa.beat.beat_track(y=y, sr=sr)
                bpms.append(float(np.atleast_1d(t)[0]))
            except Exception as e:
                log("falhou", cam, e)
        if not bpms:
            continue
        regra = E.regras(eid)
        lo, hi = regra["bpm"]
        dentro = [lo <= b <= hi or lo <= b * 2 <= hi or lo <= b / 2 <= hi for b in bpms]
        frac = round(sum(dentro) / len(dentro), 3)
        p20, p80 = (float(v) for v in np.percentile(bpms, [20, 80]))
        novo = None
        # 16/11: NAO muda a faixa. Medido: o detector de BPM do librosa puxa quase tudo para 110-130
        # (drum and bass saiu 115, uk garage 120). So vale como registro ate existir um medidor de tempo melhor.
        novo = None
        detalhe = {"trechos": len(bpms), "bpm_mediano": round(float(np.median(bpms)), 1), "faixa_hipotese": [lo, hi], "dentro_da_faixa": frac,
                   "p20_p80": [round(p20), round(p80)], "faixa_nova": novo}
        E.evidencia(eid, "Free Music Archive (Creative Commons)", "BPM medido em trechos de 30 s (medidor fraco, so registro)", None, detalhe, novo_bpm=None)
        relatorio.append({"estilo": eid, **detalhe})
        log(f"{eid:16s} n={len(bpms):2d} mediano={detalhe['bpm_mediano']:6.1f} faixa={[lo, hi]} dentro={frac} nova={novo}")
    json.dump(relatorio, open(os.path.join(SAIDA, "fma_bpm.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return relatorio


# =============================================================================== Jamendo (musicas reais livres por genero)
def jamendo(log=print, por_estilo=150):
    """Base sonora REAL por estilo: trechos de 30 s de musicas livres (Creative Commons) etiquetadas por genero.
    Aprende o prototipo de cada estilo (timbre, brilho, ritmo, voz) e mede o acerto em ARTISTAS que nao entraram."""
    import librosa
    import estilos_grafo as E
    tsv = os.path.join(BIB, "_baixados", "jamendo_autotagging_genre.tsv")
    raiz = os.path.join(BIB, "jamendo")
    mapa_tag = {}
    itens = []
    cont = collections.Counter()
    for i, linha in enumerate(open(tsv, encoding="utf-8")):
        if i == 0:
            continue
        c = linha.rstrip("\n").split("\t")
        tid, art, cam_rel, tags = c[0], c[1], c[3], [t.replace("genre---", "") for t in c[5:]]
        cam = os.path.join(raiz, cam_rel.replace("/", os.sep))
        if not os.path.exists(cam):
            alt = cam[:-4] + ".low.mp3"
            if not os.path.exists(alt):
                continue
            cam = alt
        alvos = []
        for t in tags:
            if t not in mapa_tag:
                mapa_tag[t] = E.achar(t)
            if mapa_tag[t]:
                alvos.append(mapa_tag[t])
        alvos = list(dict.fromkeys(alvos))
        if len(alvos) == 1 and cont[alvos[0]] < por_estilo:      # so faixas com UM estilo claro (sem ambiguidade)
            cont[alvos[0]] += 1
            itens.append((cam, alvos[0], art))
    estilos = [e for e, n in cont.items() if n >= 30]
    itens = [it for it in itens if it[1] in estilos]
    log(f"Jamendo: {len(itens)} faixas em {len(estilos)} estilos: {dict((e, cont[e]) for e in estilos)}")
    log("tags ligadas:", {t: e for t, e in mapa_tag.items() if e})
    X, Y, G = [], [], []
    for i, (cam, est, art) in enumerate(itens):
        try:
            dur = librosa.get_duration(path=cam)
            y, _ = librosa.load(cam, sr=22050, mono=True, offset=max(0.0, dur / 2 - 15), duration=30)
            X.append(medir(y, 22050))
            Y.append(est)
            G.append(art)
        except Exception as e:
            log("falhou", cam, e)
        if i % 200 == 0:
            log(f"jamendo: {i}/{len(itens)}")
    X = np.array(X)
    artistas = sorted(set(G))
    rng = np.random.default_rng(3)
    teste_art = set(rng.choice(artistas, max(1, len(artistas) // 5), replace=False))
    tr = [i for i, g in enumerate(G) if g not in teste_art]
    te = [i for i, g in enumerate(G) if g in teste_art]
    modelo = aprender_prototipos(X[tr], [Y[i] for i in tr], k=4)
    res = _avaliar(modelo, X[te], [Y[i] for i in te])
    # top-3: o estilo certo entre os 3 mais parecidos
    mu, sd = np.array(modelo["media"]), np.array(modelo["desvio"])
    Z = (X[te] - mu) / sd
    dist = {c: np.min(((Z[:, None, :] - np.array(ps)[None]) ** 2).sum(-1), 1) for c, ps in modelo["prototipos"].items()}
    nomes = list(dist)
    D = np.stack([dist[c] for c in nomes], 1)
    top3 = np.argsort(D, 1)[:, :3]
    res["top3"] = round(float(np.mean([Y[te[i]] in [nomes[j] for j in top3[i]] for i in range(len(te))])), 3)
    res["artistas_de_teste"] = len(teste_art)
    log("acerto de estilo em ARTISTAS fora do treino:", json.dumps(res, ensure_ascii=False))
    final = aprender_prototipos(X, Y, k=4)
    gravar_prototipos("estilo_real", final, {c: "orfeu:estilo_" + c for c in set(Y)}, res,
                      "MTG-Jamendo (musicas Creative Commons)", "estilos", log)
    os.makedirs(SAIDA, exist_ok=True)
    json.dump(res, open(os.path.join(SAIDA, "jamendo_estilo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    np.savez_compressed(os.path.join(SAIDA, "jamendo_medidas.npz"), X=X, Y=np.array(Y), G=np.array(G))
    open(os.path.join(SAIDA, "jamendo_FIM.txt"), "w").write(json.dumps(res))
    return res


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "groove":
        groove()
    elif cmd == "vocalset":
        vocalset()
    elif cmd == "nsynth":
        nsynth()
    elif cmd == "fma":
        fma()
    elif cmd == "vsco":
        vsco()
    elif cmd == "jamendo":
        jamendo()
    else:
        print(__doc__)
