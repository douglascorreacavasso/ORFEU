# -*- coding: utf-8 -*-
"""
exercicios_musica.py - os 3 EXERCICIOS do Orfeu com as musicas da lista do Douglas (17/11/2026).

Pedido do Douglas:
  1) refazer cada musica da lista com uma das vozes clonadas (catalogo: vozes do HIPNO-LAB);
  2) refazer com outros instrumentos - e identificar a letra cantada;
  3) traduzir a letra para outra lingua e cantar nessa lingua;
  por ultimo, tudo passa pelo aval dele: galeria numerada com o original do lado.

Para cada musica (trecho de 40 s onde a voz canta):
  - separa a voz e LE A LETRA (leitor de letra de fora - faster-whisper - por enquanto: o 4o pilar, ouvir a letra
    pelo grafo, ainda nao existe; isto fica marcado em cada item);
  - Exercicio 1: o motor recria a musica (cover) com a voz do catalogo como referencia e a mesma letra;
  - Exercicio 2: recria com outra instrumentacao, mesma letra e melodia;
  - Exercicio 3: a letra e traduzida (gemma3:4b local) e a musica e recriada cantada na outra lingua;
  - cada resultado e MEDIDO: a voz aparece? a letra pedida foi cantada (o leitor ouve as palavras)? a voz e do
    genero certo? -> nota guardada no grafo (simulacao_propria) e mostrada na galeria.

Roda pelo executor (trava de processo pesado; liga e desliga o motor de musica). Continua de onde parou.
Uso: python exercicios_musica.py [quantas=10]
"""
import os
import re
import sys
import json
import time
import glob
import random
import shutil
import datetime
import subprocess
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from estado_exercicios import audio_presente, reparar_audios, audios_referenciados_presentes
sys.path.insert(0, r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE")
os.chdir(AQUI)
GAL = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\GALERIA_EXERCICIOS"
TRAVA = r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\TRAVA_PROCESSO_PESADO.json"
LISTA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\lista_musicas_fone.txt"
CAT = os.path.join(AQUI, "vozes_catalogo")
OLLAMA = "http://127.0.0.1:11434"
LIMIAR_LETRA = 0.75      # 30/11 (doug): voz clonada e outros instrumentos tem de cantar EXATAMENTE a mesma letra
MAX_REFAZER = 2          # refaz ate 2 vezes, com mais fidelidade ao original; fica a melhor
LIMIAR_LETRA_TRAD = 0.6  # traduzida: quanto da letra traduzida o leitor tem de ouvir de volta
VERSAO = 3               # 07/12 (doug): os 5 arquivos por música: 1 original c/ karaokê, 2 voz da cantora em PT-BR, 3 voz da cantora
                         # em inglês com outros instrumentos (mesmo ritmo), 4 outra voz com os mesmos instrumentos, 5 outra voz +
                         # outros instrumentos + outro ritmo (mesma letra)
VERSAO_ANT = 2               # 30/11 noite (doug): estrutura da musica (verso/refrao/quantas vezes), notas, instrumentos por
                         # secao; traduzida com a VOZ DA CANTORA ORIGINAL e tradutor pronto (Argos), linha por linha
FORCA_EX3 = [0.55, 0.7, 0.42]   # forca do original em cada tentativa da traduzida
POR_RODADA = 30          # 30/11 v2: cada musica agora tem estrutura + traduzida nova + analise das versoes (~5 min)
INSTRUMENTACOES = [
    "acoustic version, nylon guitar, soft percussion, intimate",
    "orchestral version, strings, piano, cinematic",
    "bossa nova, nylon guitar, brushed drums, upright bass",
    "rock version, distorted electric guitars, live drums, bass",
    "electronic version, synthesizers, 808, deep house groove",
    "forro, accordion, zabumba bass drum, triangle",
    "jazz trio, piano, upright bass, brushed drums",
    "reggae, offbeat guitar skank, organ, deep bass",
]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------- trava e motor
def pegar_trava():
    while True:
        if not os.path.exists(TRAVA):
            try:
                fd = os.open(TRAVA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, json.dumps({"dono": "conversa Orfeu (exercicios com as musicas)",
                                         "desde": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                         "o_que": "Orfeu: 3 exercicios (voz clonada, instrumentos, traducao) com o motor de musica na GPU",
                                         "pid": os.getpid()}, ensure_ascii=False).encode("utf-8"))
                os.close(fd)
                return
            except FileExistsError:
                pass
        time.sleep(20)


def soltar_trava():
    try:
        d = json.load(open(TRAVA, encoding="utf-8"))
        if d.get("pid") == os.getpid():
            os.remove(TRAVA)
    except Exception:
        pass


def motor_vivo():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8001/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def ligar_motor(B):
    if motor_vivo():
        return None
    py = os.path.join(B.ACE_DIR, ".venv", "Scripts", "python.exe")
    env = dict(os.environ)
    env.update({"ACESTEP_API_PORT": "8001", "ACESTEP_CHECKPOINTS_DIR": B.ACE_CHECKPOINTS, "HF_HUB_OFFLINE": "1",
                "ACESTEP_LM_MODEL_PATH": "acestep-5Hz-lm-1.7B", "ACESTEP_LM_BACKEND": "pt"})
    logm = open(os.path.join(GAL, "motor.log"), "a", encoding="utf-8", errors="replace")   # 19/11: antes ia para o nada
    logm.write(time.strftime("\n===== %d/%m %H:%M motor ligado =====\n")); logm.flush()
    p = subprocess.Popen([py, "-m", "acestep.api_server"], cwd=B.ACE_DIR, env=env, stdout=logm, stderr=subprocess.STDOUT)
    for _ in range(180):
        if motor_vivo():
            return p
        time.sleep(5)
    raise RuntimeError("o motor de musica nao ligou em 15 min")


def motor_stats():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8001/v1/stats", timeout=5) as r:
            return (json.loads(r.read().decode("utf-8")).get("data") or {}).get("jobs") or {}
    except Exception:
        return {}


def pid_do_motor():
    """pid de quem escuta na porta 8001 (o motor de musica do proprio Orfeu)."""
    try:
        # 01/12: o netstat do Windows em portugues escreve "Conexoes" com acento na pagina 850; ler como UTF-8
        # quebrava (UnicodeDecodeError 0xe4), o pid nunca era achado e o motor travado nao era religado (passava do tempo)
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, timeout=20).stdout.decode("cp850", errors="replace")
        for ln in out.splitlines():
            c = ln.split()
            if len(c) >= 5 and c[1].endswith(":8001") and c[3].upper() in ("LISTENING", "ESCUTANDO"):
                return int(c[4])
    except Exception:
        pass
    return None


def religar_motor(B, proc):
    """19/11: o motor travou (1 trabalho 'rodando' para sempre, fila parada, placa a 2%) e cada pedido esperava 900 s.
    Desliga SO o motor de musica (porta 8001) e liga de novo, com a fila limpa."""
    log("motor travado", motor_stats(), "- religando")
    if proc:
        try:
            proc.terminate(); proc.wait(30)
        except Exception:
            pass
    pid = pid_do_motor()
    if pid:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    for _ in range(30):
        if not motor_vivo():
            break
        time.sleep(2)
    return ligar_motor(B)


# ------------------------------------------------------------------------------------------- escolha das musicas
def escolher(n, rng):
    import sqlite3
    c = sqlite3.connect("file:E:/NERAEL_GEP/orfeu.gep.sqlite?mode=ro", uri=True)
    cands = []
    for (f,) in c.execute("SELECT fatos FROM gep_nos WHERE tipo='arquivo' AND fatos LIKE '%\"medidas\"%' AND fatos LIKE '%voz_hz%'"):
        try:
            d = json.loads(f)
            m = d["medidas"]
            if m.get("voz") and os.path.exists(d["caminho"]) and (m.get("faixas") or {}).get("vocals", 0) >= 0.18:
                cands.append((d["caminho"], m))
        except Exception:
            pass
    c.close()
    rng.shuffle(cands)
    # 25/11: 1a passada = uma por faixa de BPM (variedade); 2a passada = completa ate n.
    # (antes a regra "uma por faixa ate a metade" travava a lista em 7, porque so existem ~7 faixas de BPM)
    escolhidas, faixas_bpm, usadas = [], set(), set()
    for cam, m in cands:
        fb = int((m.get("bpm") or 100) // 20)
        if fb not in faixas_bpm:
            faixas_bpm.add(fb)
            escolhidas.append((cam, m))
            usadas.add(cam)
    for cam, m in cands:
        if len(escolhidas) >= n:
            break
        if cam not in usadas:
            escolhidas.append((cam, m))
            usadas.add(cam)
    return escolhidas[:n]


def precisa_refazer(it):
    out = []
    for k in ("ex1", "ex2", "ex3", "ex4"):
        md = it.get(k, {}).get("medida")
        lim = LIMIAR_LETRA_TRAD if k == "ex3" else LIMIAR_LETRA
        if md and md.get("letra_cantada", 0) < lim and it[k].get("refeito", 0) < MAX_REFAZER:
            out.append(k)
    return out


def _feita(it, k):
    e = it.get(k, {})
    if e.get("pulado") or (not e.get("arquivo") and e.get("tentativas", 0) >= 3) or e.get("medida_erro"):
        return True
    return bool(e.get("medida")) and bool(e.get("analise") or e.get("analise_erro"))


def pronta(it, pasta=None):
    pasta = pasta if pasta is not None else os.path.join(GAL, f"{it['n']:03d}")
    if not audios_referenciados_presentes(it, pasta) or not audio_presente(pasta, it.get("original")):
        return False
    return it.get("versao") == VERSAO and bool(it.get("analise_original") or it.get("estrutura_erro")) \
        and all(_feita(it, k) for k in ("ex1", "ex2", "ex3", "ex4")) and not precisa_refazer(it)


def vozes_do_catalogo():
    out = []
    for f in sorted(glob.glob(os.path.join(CAT, "*", "ficha.json"))):
        try:
            with open(f, encoding="utf-8") as fp:
                d = json.load(fp)
            if not d.get("nome") or not d.get("genero"):
                continue
            refs = (os.path.join(os.path.dirname(f), a) for a in d.get("amostras", []) if isinstance(a, str))
            ref = next((a for a in refs if os.path.isfile(a) and os.path.getsize(a) > 0), None)
            if ref:
                d["ref"] = ref
                out.append(d)
        except (OSError, ValueError, TypeError, AttributeError) as ex:
            log("Ficha de voz ignorada:", f, repr(ex)[:120])
    return out


# ------------------------------------------------------------------------------------------- ouvir e traduzir
def separar_voz(cam, destino):
    import soundfile as sf
    import aprender_musicas as AM
    rms, voc, sr, _ = AM.separar(cam)
    sf.write(destino, voc, sr)
    tot = sum(rms.values()) or 1e-9
    return rms.get("vocals", 0) / tot


def ler_letra(cam_voz, idioma=None):
    import aud_base as A
    segs, info = A.whisper().transcribe(cam_voz, language=idioma, beam_size=1, vad_filter=True)
    texto = " ".join(s.text.strip() for s in segs).strip()
    return texto, getattr(info, "language", idioma or "?")


def traduzir(letra, de, para):
    nomes = {"pt": "portugues do Brasil", "en": "ingles", "es": "espanhol"}
    pedido = (f"Traduza esta letra de musica do {nomes.get(de, de)} para o {nomes.get(para, para)}. Mantenha o sentido, "
              f"linhas curtas que deem para cantar, quase o mesmo numero de silabas por linha. Responda SO com a letra "
              f"traduzida, sem explicacao.\n\n{letra}")
    corpo = json.dumps({"model": "gemma3:4b", "prompt": pedido, "stream": False, "keep_alive": "2m",
                        "options": {"temperature": 0.3}}).encode()
    q = urllib.request.Request(OLLAMA + "/api/generate", corpo, {"Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=300) as r:
        t = json.loads(r.read())["response"].strip()
    return re.sub(r"^(aqui esta|here is)[^\n]*\n", "", t, flags=re.I).strip()


def ollama_vivo():
    try:
        urllib.request.urlopen(OLLAMA + "/api/tags", timeout=3)
        return True
    except Exception:
        exe = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
        if os.path.exists(exe):
            subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(8)
            return True
        return False


def em_linhas(texto, palavras=7):
    w = texto.split()
    return "\n".join(" ".join(w[i:i + palavras]) for i in range(0, len(w), palavras))


# ------------------------------------------------------------------------------------------- medir
def medir(cam, letra_pedida, idioma, ref_genero=None):
    import aud_base as A
    tmp = cam[:-4] + "_voz.wav"
    parte_voz = separar_voz(cam, tmp)
    ouvido, _ = ler_letra(tmp, idioma)
    rec = A.recall_palavras(letra_pedida, ouvido) if letra_pedida.strip() else 0.0
    f0 = A.f0_mediana(tmp)
    genero_ouvido = "feminina" if f0 and f0 >= 165 else ("masculina" if f0 else "?")
    os.remove(tmp)
    m = {"voz_presente": round(parte_voz, 3), "letra_cantada": round(rec, 3), "leitor_ouviu": ouvido[:400],
         "f0_voz_hz": round(float(f0), 1) if f0 else None, "genero_ouvido": genero_ouvido}
    nota = 0.5 * min(1.0, rec / 0.6) + 0.3 * min(1.0, parte_voz / 0.15)
    if ref_genero:
        m["genero_certo"] = genero_ouvido == ref_genero
        nota += 0.2 * (1.0 if m["genero_certo"] else 0.0)
    else:
        nota += 0.2
    m["nota"] = round(min(1.0, nota), 3)
    return m


# ------------------------------------------------------------------------------------------- galeria
def kar(palavras):
    """legenda de KARAOKE: cada palavra com o tempo em que foi cantada (lida do audio); acende enquanto toca."""
    if not palavras:
        return '<div class="kar vazio">legenda de karaokê: ainda sendo preparada</div>'
    import html as H
    return '<div class="kar">' + " ".join(
        f'<span data-s="{p[0]}" data-e="{p[1]}">{H.escape(str(p[2]).strip())}</span>' for p in palavras) + '</div>'


def repadronizar():
    """depois de regerar a pagina, poe de volta o feedback padrao (salva sozinho, ✅/❌/🟡, 🎤)."""
    pad = r"C:\Users\Douglas\Downloads\Feedbacks\_montar\padronizar.py"
    if os.path.exists(pad):
        try:
            subprocess.run([sys.executable, "-I", pad], capture_output=True, timeout=120)
        except Exception:
            pass


CORES_SECAO = {"Intro": "#d9d4cc", "Verso": "#bcd3e6", "Pré-refrão": "#d6c8e6", "Refrão": "#f0c9a8", "Ponte": "#c4e0c4",
               "Instrumental": "#cfe0dc", "Final": "#d9d4cc", "Trecho": "#e3dccf"}


def _mmss(t):
    t = max(0, int(round(float(t))))
    return f"{t // 60}:{t % 60:02d}"


def mapa_musica(it):
    """barra da musica INTEIRA: cada parte com a sua cor; o trecho usado nos exercicios fica marcado."""
    mp = it.get("estrutura_mapa")
    if not mp:
        return ""
    import html as H
    dur = it.get("duracao_musica") or mp[-1]["fim"] or 1
    ini = float(it.get("inicio_s") or 0)
    blocos = "".join(
        f'<div class="pt" style="left:{100 * s["ini"] / dur:.2f}%;width:{100 * (s["fim"] - s["ini"]) / dur:.2f}%;background:{CORES_SECAO.get(s["nome"], "#e3dccf")}"'
        f' title="{H.escape(s["nome"])} {s["vez"]}/{s["vezes"]} · {_mmss(s["ini"])}–{_mmss(s["fim"])}">'
        f'{H.escape(s["nome"][:3] if (s["fim"] - s["ini"]) / dur < 0.08 else s["nome"])}</div>' for s in mp)
    janela = f'<div class="jan" style="left:{100 * ini / dur:.2f}%;width:{100 * min(40, dur - ini) / dur:.2f}%"></div>'
    return (f'<div class="mapa"><div class="barra">{blocos}{janela}</div>'
            f'<p class="resumo"><b>Construção da música inteira ({_mmss(dur)}):</b> {H.escape(it.get("estrutura_resumo", ""))}. '
            f'O contorno escuro é o trecho usado nos exercícios ({_mmss(ini)}–{_mmss(ini + 40)}).</p></div>')


def letra_por_secao(an, so_letra=None):
    """a letra em formato de refrao: cada SECAO com nome, vez, tempo e instrumentos; cada palavra com a NOTA cantada
    embaixo (partitura simples); as palavras acendem no tempo da musica (karaoke)."""
    import html as H
    if not an or not an.get("secoes"):
        return '<div class="kar vazio">análise da construção: ainda sendo preparada</div>'
    blocos = []
    for i, s in enumerate(an["secoes"]):
        ls = [l for l in an.get("linhas", []) if l.get("secao") == i]
        vez = f' {s.get("vez")}/{s.get("vezes")}' if s.get("vezes") and s.get("vezes") > 1 else ""
        inst = " · ".join(s.get("instrumentos") or []) or "—"
        linhas_html = []
        for l in ls:
            pal = l.get("palavras") or []
            ws = "".join(f'<span class="w{" errada" if "errada" in p[3:] else ""}" data-s="{p[0]}" data-e="{p[1]}"'
                         f'{" title=\"pronunciou diferente da voz original\"" if "errada" in p[3:] else ""}><b>{H.escape(str(p[2]))}</b>'
                         f'<i>{H.escape(str(p[3])) if len(p) > 3 and p[3] != "errada" else ""}</i></span>' for p in pal)
            rep = f'<em class="rep">volta {l["repete"]}× na música</em>' if l.get("repete") else ""
            linhas_html.append(f'<div class="lin">{ws}{rep}</div>')
        if so_letra is not None:
            pedida = [t for l, t in zip(an.get("linhas", []), so_letra) if l.get("secao") == i]
            if pedida:
                linhas_html.append('<div class="pedida">letra pedida: ' + H.escape(" / ".join(pedida)) + '</div>')
        corpo = "".join(linhas_html) or '<div class="lin so">(só instrumentos)</div>'
        blocos.append(f'<div class="sec" data-s="{s["ini"]}" data-e="{s["fim"]}" style="border-left-color:{CORES_SECAO.get(s.get("nome"), "#e3dccf")}">'
                      f'<div class="sech"><b>{H.escape(str(s.get("nome") or "Parte"))}{vez}</b> · {_mmss(s["ini"])}–{_mmss(s["fim"])}'
                      f'<span class="inst">🎸 {H.escape(inst)}</span></div>{corpo}</div>')
    return '<div class="kar">' + "".join(blocos) + '</div>'


def _versao_sem_secoes(e, an_orig):
    """versao ainda sem analise propria: usa o karaoke antigo, se houver, dentro das secoes do original."""
    if e.get("analise"):
        return e["analise"]
    pal = e.get("karaoke") or []
    if not pal or not an_orig:
        return None
    secs = an_orig.get("secoes") or []
    linhas = [{"palavras": [p], "secao": next((i for i, s in enumerate(secs) if s["ini"] <= p[0] < s["fim"]), 0)} for p in pal]
    return {"secoes": [dict(s, instrumentos=[]) for s in secs], "linhas": linhas}


def galeria():
    import html as H
    itens = []
    for f in sorted(glob.glob(os.path.join(GAL, "[0-9][0-9][0-9]", "item.json"))):
        itens.append(json.load(open(f, encoding="utf-8")))
    cards = []
    for it in itens:
        n = it["n"]
        ao = it.get("analise_original")

        def bloco(chave, titulo, extra="", so_letra=None):
            e = it.get(chave)
            arquivo = (e or {}).get("arquivo")
            existe = audio_presente(os.path.join(GAL, f"{n:03d}"), arquivo)
            if not existe:
                motivo = ("Áudio ausente no disco; precisa ser regenerado" if arquivo else
                          (e or {}).get("pulado") or (e or {}).get("erro") or "Aguardando geração pelo Orfeu")
                return f'<div class="ex"><h4>{titulo}</h4>{extra}<p class="falta">{H.escape(str(motivo))}</p></div>'
            md = e.get("medida", {})
            tom = f' · tom da voz {md["dif_tom_semitons"]:+} semitons do original' if md.get("dif_tom_semitons") is not None else ""
            pk = (e.get("analise") or {}).get("professor") or {}
            if pk:
                nat = pk.get("naturalidade") or {}
                tom += (f' · naturalidade {round(100 * (nat.get("nota") or 0))}% da voz humana'
                        + (" (robótica: " + ", ".join(nat.get("o_que_falta") or []) + ")" if nat.get("robotica") else "")
                        + f' · pronúncia: {len(pk.get("erradas") or [])} de {pk.get("comparadas", 0)} palavras diferentes da original')
            return (f'<div class="ex"><h4>{titulo}</h4>{extra}<audio controls preload="none" src="{n:03d}/{e["arquivo"]}"></audio>'
                    f'{letra_por_secao(_versao_sem_secoes(e, ao), so_letra)}'
                    f'<p class="med">letra cantada {round(100 * md.get("letra_cantada", 0))}% · voz {round(100 * md.get("voz_presente", 0))}%'
                    f'{" · voz " + md.get("genero_ouvido", "") if md.get("genero_ouvido") else ""}{tom} · nota {md.get("nota", "?")}</p>'
                    f'<label>Sua nota <select data-n="{n}" data-ex="{chave}"><option></option><option>1</option><option>2</option>'
                    f'<option>3</option><option>4</option><option>5</option></select></label>'
                    f'<textarea data-n="{n}" data-ex="{chave}" placeholder="o que achou"></textarea></div>')
        e3 = it.get("ex3", {})
        trad = ""
        if e3.get("letra"):
            trad = (f'<p class="sub">tradutor: {H.escape(e3.get("tradutor", ""))} · voz: a da cantora original</p>'
                    f'<details><summary>letra traduzida por seção</summary><pre>{H.escape(e3.get("letra_tags") or e3["letra"])}</pre></details>')
        orig_kar = letra_por_secao(ao) if ao else letra_por_secao(_versao_sem_secoes({"karaoke": it.get("karaoke_original")}, None))
        cards.append(f'''<section class="card"><h3>{n:03d} · {H.escape(it["titulo"])}</h3>
  {mapa_musica(it)}
  <div class="grade">
   <div class="ex orig"><h4>1 · Original (trecho), com a letra acendendo</h4><audio controls preload="none" src="{n:03d}/{it["original"]}"></audio>{orig_kar}
     <details><summary>letra com as tags que o motor recebe ({it.get("idioma", "?")})</summary><pre>{H.escape(it.get("letra_tags") or it.get("letra", ""))}</pre></details></div>
   {bloco("ex3", "2 · A voz dela, em português (" + H.escape(e3.get("idioma", "")) + "), mesma música e mesma batida", trad, e3.get("linhas"))}
   {bloco("ex2", "3 · A voz dela, letra original, outros instrumentos, mesmo ritmo", '<p class="sub">' + H.escape(it.get("ex2", {}).get("instrumentos", "")) + '</p>')}
   {bloco("ex1", "4 · Outra voz (" + H.escape(it.get("ex1", {}).get("voz", "")) + "), mesmos instrumentos")}
   {bloco("ex4", "5 · Outra voz, outros instrumentos e outro ritmo", '<p class="sub">' + H.escape(it.get("ex4", {}).get("voz", "")) + " · " + H.escape(it.get("ex4", {}).get("instrumentos", "")) + (" · " + str(it.get("ex4", {}).get("bpm")) + " BPM" if it.get("ex4", {}).get("bpm") else "") + '</p>')}
  </div></section>''')
    legenda = "".join(f'<span class="lg" style="background:{c}">{k}</span>' for k, c in CORES_SECAO.items() if k != "Trecho")
    html = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orfeu - exercicios para o aval</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;background:#f4f1ec;color:#2f2a26;margin:0;padding:16px;font-size:17px}}
h1{{font-size:24px}} .card{{background:#fffdf9;border:1px solid #e3dccf;border-radius:12px;padding:12px 14px;margin:14px 0}}
.grade{{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}}
.ex{{background:#f8f4ee;border-radius:10px;padding:10px;min-width:0}} .orig{{background:#eef3f6}}
h3{{margin:4px 0 8px}} h4{{margin:0 0 6px;font-size:16px}} audio{{width:100%}} .med{{font-size:14px;color:#6b5f55}}
.sub{{font-size:14px;color:#7a6b60;margin:0 0 4px}} .falta{{color:#a05a4a}} textarea{{width:100%;min-height:44px;font-size:15px;box-sizing:border-box}}
pre{{white-space:pre-wrap;font-size:14px}} #barra{{position:sticky;top:0;background:#f4f1ec;padding:8px 0;border-bottom:1px solid #e3dccf;z-index:5}}
button{{font-size:16px;padding:8px 14px;border-radius:8px;border:1px solid #bfb3a3;background:#fff;cursor:pointer}}
#saida{{width:100%;min-height:60px;font-size:13px}}
.mapa{{margin:4px 0 10px}} .barra{{position:relative;height:30px;border-radius:6px;overflow:hidden;background:#eee8df}}
.pt{{position:absolute;top:0;bottom:0;font-size:11px;line-height:30px;text-align:center;overflow:hidden;white-space:nowrap;border-right:1px solid #fffdf9;color:#4a423b}}
.jan{{position:absolute;top:0;bottom:0;border:3px solid #5a4636;border-radius:4px;box-sizing:border-box}}
.resumo{{font-size:14px;color:#5f544b;margin:6px 0 0}}
.kar{{margin-top:6px;padding:6px;border-radius:8px;background:#fffdf9;border:1px solid #e3dccf;max-height:340px;overflow-y:auto}}
.kar.vazio{{font-size:13px;color:#9a8f86}}
.sec{{border-left:6px solid #e3dccf;padding:4px 6px 6px 8px;margin:6px 0;border-radius:4px}} .sec.agora{{background:#fbf3e8}}
.sech{{font-size:13px;color:#5f544b;margin-bottom:2px}} .inst{{display:block;font-size:12px;color:#7a6b60}}
.lin{{margin:3px 0;line-height:1.2}} .lin.so{{font-size:13px;color:#9a8f86}}
.w{{display:inline-block;text-align:center;margin:0 3px 2px 0;padding:1px 2px;border-radius:4px;cursor:pointer}}
.w b{{display:block;font-weight:normal;font-size:17px;color:#9a8f86}} .w i{{display:block;font-style:normal;font-size:11px;color:#a89c90;font-family:Consolas,monospace}}
.w.ja b{{color:#2f2a26}} .w.agora{{background:#c07a52}} .w.agora b,.w.agora i{{color:#fff}}
.rep{{font-size:11px;color:#a0826a;margin-left:4px}} .w.errada b{{text-decoration:underline wavy #b5655a;text-underline-offset:3px}} .pedida{{font-size:13px;color:#6b5f55;margin-top:3px}}
.lg{{display:inline-block;padding:2px 8px;border-radius:10px;margin:2px;font-size:13px}}
.legenda{{background:#fffdf9;border:1px solid #e3dccf;border-radius:10px;padding:8px 12px;font-size:14px}}
</style></head><body>
<h1>Orfeu · exercícios com as suas músicas ({len(itens)} músicas)</h1>
<div class="legenda"><b>Como ler:</b> no alto de cada música, a construção da música inteira (cada parte com uma cor; o contorno escuro é o
trecho usado). Em cada uma das 4 colunas, a letra vem separada por parte: nome da parte e quantas vezes ela aparece na música
(ex.: Refrão 2/3 = segunda de três vezes), o tempo, os instrumentos que tocam nela (🎸) e, embaixo de cada palavra, a nota cantada
(C4 = dó central, D = ré, E = mi, F = fá, G = sol, A = lá, B = si, # = sustenido). Palavra com <span style="text-decoration:underline wavy #b5655a">sublinhado ondulado</span>
= a versão pronunciou diferente da voz original (o karaokê da voz humana é o professor do ouvido do ORFEU). Ao tocar, a palavra cantada acende
<span class="w agora" style="cursor:default"><b>assim</b></span>; toque numa palavra para ir até ela. Tocar um áudio pausa os outros.
<br>Cores das partes: {legenda}
<br>A letra e o tempo de cada palavra são lidos por um leitor de fora (faster-whisper); a tradução é do Argos Translate (programa de
tradução livre, local); a traduzida usa como referência a voz da cantora original, separada do trecho.</div>
<div id="barra"><button onclick="salvar()">💾 Salvar minhas notas (arquivo em Downloads)</button>
 <button onclick="copiar()">📋 Copiar</button> <span id="ok"></span>
 <textarea id="saida" readonly placeholder="aqui aparece o que você anotou (copie se o arquivo não salvar)"></textarea></div>
{"".join(cards)}
<script>
function notas(){{const o={{}};document.querySelectorAll('[data-n]').forEach(e=>{{const k=e.dataset.n+'_'+e.dataset.ex;o[k]=o[k]||{{}};
 if(e.tagName==='SELECT')o[k].nota=e.value;else o[k].comentario=e.value;}});
 const f={{}};for(const k in o){{if(o[k].nota||o[k].comentario)f[k]=o[k];}}return f;}}
function atualizar(){{document.getElementById('saida').value=JSON.stringify(notas(),null,1);}}
document.addEventListener('input',atualizar);document.addEventListener('change',atualizar);
function salvar(){{atualizar();const b=new Blob([document.getElementById('saida').value],{{type:'application/json'}});
 const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='ORFEU_AVAL_EXERCICIOS.json';document.body.appendChild(a);a.click();
 document.getElementById('ok').textContent='arquivo ORFEU_AVAL_EXERCICIOS.json salvo em Downloads';}}
function copiar(){{const t=document.getElementById('saida');atualizar();t.select();try{{document.execCommand('copy');document.getElementById('ok').textContent='copiado';}}catch(e){{}}}}
// um audio por vez (deu play num, os outros pausam)
document.addEventListener('play',ev=>{{document.querySelectorAll('audio').forEach(a=>{{if(a!==ev.target&&!a.paused)a.pause();}});}},true);
// karaoke por secao: a palavra cantada e a parte da musica acendem no tempo do audio
document.querySelectorAll('audio').forEach(a=>{{const box=a.closest('.ex'); const k=box&&box.querySelector('.kar'); if(!k)return;
 const ws=[...k.querySelectorAll('.w')], ss=[...k.querySelectorAll('.sec')]; let ult=null;
 a.addEventListener('timeupdate',()=>{{const t=a.currentTime; let atual=null;
  ss.forEach(s=>s.classList.toggle('agora',+s.dataset.s<=t&&t<+s.dataset.e));
  ws.forEach(p=>{{const s=+p.dataset.s,e=+p.dataset.e; p.classList.toggle('ja',e<=t); const on=s<=t&&t<e+0.15; p.classList.toggle('agora',on); if(on)atual=p;}});
  if(atual&&atual!==ult){{ult=atual; k.scrollTop=atual.offsetTop-k.offsetTop-60;}} }});
 ws.forEach(p=>p.onclick=()=>{{a.currentTime=+p.dataset.s; a.play();}}); }});
</script></body></html>'''
    open(os.path.join(GAL, "index.html"), "w", encoding="utf-8").write(html)
    repadronizar()


# ------------------------------------------------------------------------------------------- principal
def main(quantas=10):
    import backend as B
    import orfeu_gep as G
    import motor_voz as MV
    os.makedirs(GAL, exist_ok=True)
    rng = random.Random(17112026)
    vozes = vozes_do_catalogo()
    lista_arq = os.path.join(GAL, "lista.json")
    lista = json.load(open(lista_arq, encoding="utf-8")) if os.path.exists(lista_arq) else []
    if len(lista) < quantas:                      # 18/11: a lista cresce em lotes (as primeiras ficam com o mesmo numero)
        ja = {x["caminho"] for x in lista}
        for c, m in escolher(quantas + len(ja), rng):
            if c in ja:
                continue
            lista.append({"n": len(lista) + 1, "caminho": c,
                          "medidas": {k: m.get(k) for k in ("bpm", "tom", "escala", "melhor_trecho_s", "duracao_s")}})
            ja.add(c)
            if len(lista) >= quantas:
                break
        json.dump(lista, open(lista_arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(len(lista), "musicas;", len(vozes), "vozes no catalogo")
    if not vozes:
        log("Nenhuma referência vocal válida. Restaure o catálogo e execute novamente.")
        galeria()
        return
    pegar_trava()
    proc = None
    try:
        proc = ligar_motor(B)
        if motor_stats().get("running") and motor_stats().get("queued"):   # 19/11: sobrou motor travado de antes
            proc = religar_motor(B, proc)
        MOTOR = [proc]; ESPERA = [900]
        tem_ollama = ollama_vivo()
        ff = MV._ffmpeg()
        feitas_agora = 0
        for item in lista:
            n = item["n"]
            pasta = os.path.join(GAL, f"{n:03d}")
            arq_pronto = os.path.join(pasta, "item.json")
            if os.path.exists(arq_pronto) and pronta(json.load(open(arq_pronto, encoding="utf-8")), pasta):
                continue                              # ja feita (retoma de onde parou, inclusive depois de reiniciar o PC)
            if feitas_agora >= POR_RODADA:
                log(f"{POR_RODADA} musicas nesta rodada: solto a placa de video; o executor chama de novo")
                break
            feitas_agora += 1
            os.makedirs(pasta, exist_ok=True)
            arq_item = os.path.join(pasta, "item.json")
            it = json.load(open(arq_item, encoding="utf-8")) if os.path.exists(arq_item) else {
                "n": n, "titulo": os.path.splitext(os.path.basename(item["caminho"]))[0][:90], "fonte": item["caminho"]}
            reparados = reparar_audios(it, pasta)
            if reparados:
                log("Exercícios com áudio ausente; reagendados:", n, reparados)
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            # trecho de 40 s onde a voz canta
            if not audio_presente(pasta, it.get("original")):
                mt = (item["medidas"].get("melhor_trecho_s") or {}).get("vocals")
                dur = item["medidas"].get("duracao_s") or 180
                ini = float(it["inicio_s"]) if it.get("inicio_s") is not None else max(0.0, (mt or dur / 2) - 8)
                subprocess.run([ff, "-y", "-v", "error", "-ss", str(ini), "-t", "40", "-i", item["caminho"], "-ac", "2", "-ar", "44100",
                                os.path.join(pasta, "original.wav")], check=True)
                it["original"] = "original.wav"
                it["inicio_s"] = round(ini, 1)
            orig = os.path.join(pasta, "original.wav")
            if not it.get("letra"):
                voz_tmp = os.path.join(pasta, "_voz_original.wav")
                it["voz_presente_original"] = round(separar_voz(orig, voz_tmp), 3)
                letra, lang = ler_letra(voz_tmp)
                os.remove(voz_tmp)
                it["letra"], it["idioma"] = em_linhas(letra), lang
                it["leitor_letra"] = "faster-whisper medium (de fora, so referencia)"
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            letra, lang = it["letra"], it.get("idioma") or "pt"
            if (it.get("versao") or 1) < 2:
                # 30/11 noite: o Orfeu entende a CONSTRUCAO da musica inteira (verso, pre-refrao, refrao, quantas vezes,
                # notas da melodia, instrumentos de cada parte) e guarda a voz da cantora deste trecho
                import analise_musica as AN
                fonte = it.get("fonte") if os.path.exists(it.get("fonte") or "") else orig
                ini0 = float(it.get("inicio_s") or 0) if fonte != orig else 0.0
                try:
                    est = AN.estrutura(fonte, lang, guardar_voz=(os.path.join(pasta, "voz_original.wav"), ini0, ini0 + 40))
                    json.dump(est, open(os.path.join(pasta, "estrutura.json"), "w", encoding="utf-8"), ensure_ascii=False)
                    it["analise_original"] = AN.janela(est, ini0, ini0 + 40)
                    it["estrutura_resumo"] = est["resumo"]
                    it["estrutura_mapa"] = [{k: s_[k] for k in ("ini", "fim", "nome", "vez", "vezes")} for s_ in est["secoes"]]
                    it["duracao_musica"] = est["duracao"]
                    it["letra_tags"] = AN.letra_com_tags(it["analise_original"])
                    it.pop("estrutura_erro", None)
                except Exception as ex:
                    it["estrutura_erro"] = repr(ex)[:200]
                    log("estrutura falhou", n, repr(ex)[:160])
                # a traduzida antiga (voz inventada, traducao em pedacos) sai; a nova fica no mesmo lugar
                e3 = it.get("ex3", {})
                if e3.get("arquivo") and os.path.exists(os.path.join(pasta, e3["arquivo"])):
                    os.remove(os.path.join(pasta, e3["arquivo"]))
                it["ex3"] = {}
                for k in ("ex1", "ex2"):
                    it.get(k, {}).pop("analise", None)
                    it.get(k, {}).pop("karaoke", None)
                it.pop("karaoke_original", None)
                it["versao"] = 2
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            if (it.get("versao") or 1) < 3:
                # 07/12 (doug): o arquivo 3 passa a ser a VOZ DA CANTORA em inglês com outros instrumentos, e o 5 outra voz com
                # outros instrumentos e OUTRO RITMO: as versões antigas desses dois saem e são refeitas no mesmo lugar
                for k in ("ex2", "ex4"):
                    e_ = it.get(k, {})
                    if e_.get("arquivo") and os.path.exists(os.path.join(pasta, e_["arquivo"])):
                        os.remove(os.path.join(pasta, e_["arquivo"]))
                    it[k] = {}
                it["versao"] = VERSAO
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            letra_motor = it.get("letra_tags") or letra          # letra com [Verse]/[Chorus] para o motor
            voz_cantora = os.path.join(pasta, "voz_original.wav")
            estilo_base = f"{item['medidas'].get('bpm') and int(item['medidas']['bpm'])} bpm, {item['medidas'].get('tom') or ''} {item['medidas'].get('escala') or ''}".strip()

            def gerar(chave, prompt, letra_usada, ref=None, forca=0.6, idioma=None):
                if it.get(chave, {}).get("arquivo") or it.get(chave, {}).get("tentativas", 0) >= 3:
                    return
                corpo = {"task_type": "cover", "src_audio_path": orig, "prompt": prompt, "lyrics": letra_usada or "[Instrumental]",
                         "audio_format": "mp3", "batch_size": 1, "audio_cover_strength": forca}
                if ref:
                    corpo["reference_audio_path"] = ref
                if idioma:
                    corpo["vocal_language"] = idioma
                corpo["thinking"] = False            # sem o LM: cabe com 6 GB livres na placa
                t = time.time()
                try:
                    try:
                        dados = B._ace_gerar(dict(corpo), timeout=ESPERA[0])
                    except RuntimeError as e1:
                        if "tempo esgotado" not in str(e1):
                            raise
                        MOTOR[0] = religar_motor(B, MOTOR[0])     # 19/11: motor travado -> religa e tenta de novo
                        dados = B._ace_gerar(dict(corpo), timeout=900)
                    ESPERA[0] = 420
                    src = B._resolver_local(dados["url"])
                    nome = f"{chave}.mp3"
                    shutil.copyfile(src, os.path.join(pasta, nome))
                    os.remove(src)
                    it.setdefault(chave, {})["arquivo"] = nome
                    it[chave]["segundos"] = round(time.time() - t)
                except Exception as e:
                    it.setdefault(chave, {})["erro"] = repr(e)[:200]
                    it[chave]["tentativas"] = it[chave].get("tentativas", 0) + 1
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

            # 30/11: versao que nao cantou a mesma letra -> guarda a antiga ao lado e refaz com mais fidelidade ao original
            refazendo = {}
            for k in precisa_refazer(it):
                antigo = os.path.join(pasta, f"{k}_antigo.mp3")
                if os.path.exists(os.path.join(pasta, it[k]["arquivo"])):
                    os.replace(os.path.join(pasta, it[k]["arquivo"]), antigo)
                refazendo[k] = {"arquivo": f"{k}_antigo.mp3", "medida": it[k].pop("medida")}
                it[k].pop("arquivo", None)
                it[k].pop("karaoke", None)
                it[k].pop("analise", None)
                it[k]["refeito"] = it[k].get("refeito", 0) + 1
            reforco = {k: 0.2 + 0.1 * it[k].get("refeito", 0) for k in refazendo}
            # 1) voz clonada do catalogo
            voz = vozes[(n - 1) % len(vozes)]
            it.setdefault("ex1", {})["voz"] = voz["nome"]
            gerar("ex1", f"{voz['genero']} vocals, same song, same melody, same instruments, same arrangement, same rhythm and exactly the same lyrics, {estilo_base}", letra_motor, ref=voz["ref"],
                  forca=min(0.95, 0.55 + reforco.get("ex1", 0)), idioma=lang)
            # 5) 07/12 (doug): OUTRA voz, outros instrumentos e OUTRO RITMO, com a mesma letra
            outras = [v for v in vozes if v["nome"] != voz["nome"]] or vozes
            voz4 = outras[(n + 2) % len(outras)]
            inst4 = INSTRUMENTACOES[(n + 3) % len(INSTRUMENTACOES)]
            bpm0 = float(item["medidas"].get("bpm") or 100)
            bpm4 = int(round(bpm0 * (0.8 if bpm0 >= 110 else 1.25)))
            it.setdefault("ex4", {}).update({"voz": voz4["nome"], "instrumentos": inst4, "bpm": bpm4})
            gerar("ex4", f"{voz4['genero']} vocals, {inst4}, a different rhythm and groove at {bpm4} bpm, exactly the same lyrics",
                  letra_motor, ref=voz4["ref"], forca=min(0.95, 0.35 + reforco.get("ex4", 0)), idioma=lang)
            # 3) 07/12 (doug): a VOZ DA CANTORA cantando a mesma letra em inglês (a original), outros instrumentos, MESMO ritmo
            inst = INSTRUMENTACOES[(n - 1) % len(INSTRUMENTACOES)]
            it.setdefault("ex2", {})["instrumentos"] = inst
            gerar("ex2", f"same singer and same voice as the reference vocals, exactly the same lyrics in the original language, same melody, "
                         f"same rhythm and same tempo ({estilo_base}), new arrangement: {inst}", letra_motor,
                  ref=voz_cantora if os.path.exists(voz_cantora) else None, forca=min(0.95, 0.5 + reforco.get("ex2", 0)), idioma=lang)
            # 3) traducao
            para = "en" if lang == "pt" else "pt"
            e3 = it.setdefault("ex3", {})
            ao = it.get("analise_original") or {}
            if not e3.get("letra") and not e3.get("pulado"):
                import traducao_letra as TL
                import analise_musica as AN
                if lang not in ("en", "es", "pt"):
                    e3["pulado"] = f"sem tradutor instalado para a lingua '{lang}' (instalados: ingles e espanhol <-> portugues)"
                elif not ao.get("linhas"):
                    e3["pulado"] = "o leitor nao achou letra cantada neste trecho"
                else:
                    try:
                        linhas = [l["texto"] for l in ao["linhas"]]
                        tr = TL.traduzir_linhas(linhas, lang, para, [l["secao"] for l in ao["linhas"]])
                        e3.update({"letra": "\n".join(tr), "letra_tags": AN.letra_com_tags(ao, tr), "linhas": tr,
                                   "idioma": para, "tradutor": TL.PROGRAMA})
                    except Exception as e:
                        e3["erro"] = "traducao: " + repr(e)[:160]
                json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            if e3.get("letra"):
                lingua = "English" if para == "en" else "Brazilian Portuguese"
                gerar("ex3", f"same singer and same voice as the reference vocals, same melody, same rhythm and same arrangement, "
                             f"{estilo_base}, sung in {lingua}",
                      e3.get("letra_tags") or e3["letra"], ref=voz_cantora if os.path.exists(voz_cantora) else None,
                      forca=FORCA_EX3[min(e3.get("refeito", 0), len(FORCA_EX3) - 1)], idioma=para)
            # medidas + grafo
            for chave, pedida, idi, gen in (("ex1", letra, lang, voz.get("genero")), ("ex2", letra, lang, None),
                                            ("ex3", it.get("ex3", {}).get("letra", ""), para, None), ("ex4", letra, lang, voz4.get("genero"))):
                if it.get(chave, {}).get("pulado"):
                    continue
                e = it.get(chave, {})
                if e.get("arquivo") and not e.get("medida"):
                    try:
                        e["medida"] = medir(os.path.join(pasta, e["arquivo"]), pedida, idi, gen)
                        ep = G.registrar({"ex1": "clonar_voz", "ex2": "recriar_estilo", "ex3": "compor", "ex4": "clonar_voz"}[chave],
                                         f"exercicio {chave} musica {n}: {it['titulo']}"[:600],
                                         {"letra_cantada": e["medida"]["letra_cantada"], "voz_presente": e["medida"]["voz_presente"]},
                                         os.path.join(pasta, e["arquivo"]), conceitos=["exercicio " + chave], log=log)
                        if ep:                       # nota da MEDIDA automatica: simulacao_propria, nunca douglas_feedback
                            gg = G._gep()
                            try:
                                gg.feedback(ep, e["medida"]["nota"], "medida automatica do exercicio", origem="simulacao_propria")
                            finally:
                                gg.fechar()
                    except Exception as ex:
                        e["medida_erro"] = repr(ex)[:200]
            for k, velho in refazendo.items():
                novo = it.get(k, {}).get("medida")
                cam_antigo = os.path.join(pasta, velho["arquivo"])
                if novo and novo.get("letra_cantada", 0) >= velho["medida"].get("letra_cantada", 0):
                    if os.path.exists(cam_antigo):
                        os.remove(cam_antigo)                 # a nova cantou mais da letra: a antiga sai
                    it[k]["letra_antes_de_refazer"] = velho["medida"].get("letra_cantada")
                else:                                         # a antiga era melhor: volta para o lugar
                    if it.get(k, {}).get("arquivo") and os.path.exists(os.path.join(pasta, it[k]["arquivo"])):
                        os.remove(os.path.join(pasta, it[k]["arquivo"]))
                    if os.path.exists(cam_antigo):
                        os.replace(cam_antigo, os.path.join(pasta, f"{k}.mp3"))
                    it[k]["arquivo"], it[k]["medida"] = f"{k}.mp3", velho["medida"]
                log(f"musica {n} {k} refeita: letra {velho['medida'].get('letra_cantada')} -> {(novo or {}).get('letra_cantada')}")
            import analise_musica as AN
            prof = None
            try:                                              # 06/12: a voz humana original é o professor do karaokê
                if os.path.exists(voz_cantora) and ao.get("palavras"):
                    import librosa
                    import professor_karaoke as PK
                    vo, _ = librosa.load(voz_cantora, sr=PK.SR, mono=True)
                    prof = {"voz": vo, "palavras": [p[:3] for p in ao["palavras"]], "variacao": PK.variacao(vo)}
            except Exception as ex:
                log("professor do karaoke sem a voz original:", repr(ex)[:120])
            for k in ("ex1", "ex2", "ex3", "ex4"):
                e = it.get(k, {})
                if e.get("arquivo") and e.get("medida") and not e.get("analise") and os.path.exists(os.path.join(pasta, e["arquivo"])):
                    try:
                        idi = e.get("idioma") if k == "ex3" else lang
                        e["analise"] = AN.analisar_versao(os.path.join(pasta, e["arquivo"]), idi, ao.get("secoes") or
                                                          [{"ini": 0.0, "fim": 40.0, "nome": "Trecho", "vez": 1, "vezes": 1}],
                                                          professor=prof if k != "ex3" else None)   # a traduzida tem outras palavras
                        pk = e["analise"].get("professor")
                        if pk:
                            G.registrar("professor_karaoke", f"{k} musica {n}: {it['titulo']}"[:300],
                                        {"naturalidade": float(pk["naturalidade"].get("nota") or 0), "palavras_comparadas": float(pk["comparadas"]),
                                         "palavras_erradas": float(len(pk["erradas"]))}, os.path.join(pasta, e["arquivo"]),
                                        conceitos=["pronuncia " + w.lower() for w in pk["erradas"][:15]] +
                                                  ["fala robotica: " + x for x in pk["naturalidade"].get("o_que_falta", [])], log=log)
                        e.pop("analise_erro", None)
                        f_or, f_v = ao.get("f0_voz_hz"), e["analise"].get("f0_voz_hz")
                        if f_or and f_v:                 # a voz da versao esta no tom da voz original?
                            import math
                            e["medida"]["dif_tom_semitons"] = round(12 * math.log2(f_v / f_or), 1)
                    except Exception as ex:
                        e["analise_erro"] = repr(ex)[:200]
            json.dump(it, open(arq_item, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            galeria()
            log(f"musica {n} pronta:", {k: it.get(k, {}).get("medida", {}).get("nota") for k in ("ex1", "ex2", "ex3", "ex4")})
    finally:
        proc = MOTOR[0] if "MOTOR" in dir() else proc
        if proc:
            proc.terminate()
        soltar_trava()
    galeria()
    feitos = sum(1 for f in glob.glob(os.path.join(GAL, "[0-9][0-9][0-9]*", "item.json"))
                 if pronta(json.load(open(f, encoding="utf-8")), os.path.dirname(f)))
    log(f"{feitos} de {len(lista)} musicas com os 3 exercicios medidos")
    if feitos >= quantas:
        open(os.path.join(GAL, "FIM.txt"), "w").write(time.strftime("%Y-%m-%d %H:%M"))
        log("FIM")


if __name__ == "__main__":
    if "--galeria" in sys.argv[1:]:
        os.makedirs(GAL, exist_ok=True)
        galeria()
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 10)
