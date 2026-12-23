# -*- coding: utf-8 -*-
"""
aprender_musicas.py - o Orfeu aprende com as musicas do Douglas (15/11/2026).

Pedido do Douglas: usar as musicas do PC (a pasta do fone, "as que eu gosto")
como base de dados para o Orfeu aprender a separar instrumentos e vozes, a
naturalidade e os tons de voz. Tudo vira GRAFO (contrato GEP V1), so como
referencia: nenhum arquivo de musica e copiado; o grafo guarda caminho, sha256
e as medidas.

Para cada musica (trecho de 30 s do meio):
  - DNA sonoro (energia, brilho, graves/agudos, naturalidade, tom, escala...)
  - separacao em 4 faixas (Demucs): quanto de voz, bateria, baixo e outros
  - a voz separada: tom medio (Hz), extensao (semitons), grave/media/aguda
  - BPM
e grava: no 'arquivo' da musica + nos 'padrao' (faixa de BPM, tom, voz grave,
bateria forte...) ligados por 'exemplo_de'. Musicas com o mesmo padrao se
reforcam (frequencia de uso). Como e a pasta que o Douglas disse que gosta, cada
musica ganha nota 0,8 de origem douglas_feedback.

Respeita a trava de processo pesado (uma vaga por lote de 40 musicas) e
continua de onde parou (progresso em E:\\ORFEU_TRABALHO\\aprender_musicas_progresso.json).
"""
import os
import sys
import json
import time
import datetime
import tempfile
import subprocess
import traceback

APP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP)
os.chdir(APP)
TRAVA = r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\TRAVA_PROCESSO_PESADO.json"
LISTA = __import__("portabilidade").trabalho(r"lista_musicas_fone.txt")
PROGRESSO = __import__("portabilidade").trabalho(r"aprender_musicas_progresso.json")
FIM = __import__("portabilidade").trabalho(r"aprender_musicas_FIM.txt")
LOTE = 40
TMP = os.path.join(tempfile.gettempdir(), "orfeu_aprender")
os.makedirs(TMP, exist_ok=True)


def pegar_trava(o_que):
    while True:
        if not os.path.exists(TRAVA):
            try:
                fd = os.open(TRAVA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, json.dumps({"dono": "conversa Orfeu (aprender com as musicas do Douglas)",
                                         "desde": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                         "o_que": o_que, "pid": os.getpid()}, ensure_ascii=False).encode("utf-8"))
                os.close(fd)
                return
            except FileExistsError:
                pass
        time.sleep(20)


def soltar_trava():
    try:
        d = json.load(open(TRAVA, encoding="utf-8"))
        if "Orfeu" in d.get("dono", "") and d.get("pid") == os.getpid():
            os.remove(TRAVA)
    except Exception:
        pass


def faixa_bpm(b):
    for lo, hi, nome in ((0, 70, "muito_lento"), (70, 90, "lento"), (90, 110, "medio"), (110, 130, "animado"),
                         (130, 150, "rapido"), (150, 999, "muito_rapido")):
        if lo <= b < hi:
            return nome
    return "desconhecido"


def nivel(v, cortes=(33, 66), nomes=("baixo", "medio", "alto")):
    v = float(v or 0)
    return nomes[0] if v < cortes[0] else (nomes[1] if v < cortes[1] else nomes[2])


_demucs = None


def separar(wav):
    import numpy as np
    import torch
    import librosa
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    global _demucs
    if _demucs is None:
        _demucs = get_model("htdemucs_6s").eval()   # 16/11: 6 faixas (voz, bateria, baixo, guitarra, piano, resto)
    y, sr = librosa.load(wav, sr=_demucs.samplerate, mono=False)
    if y.ndim == 1:
        y = np.stack([y, y])
    with torch.no_grad():
        out = apply_model(_demucs, torch.tensor(y, dtype=torch.float32)[None],
                          device="cuda" if torch.cuda.is_available() else "cpu")[0]
    rms = {n: float(out[i].pow(2).mean().sqrt()) for i, n in enumerate(_demucs.sources)}
    voc = out[_demucs.sources.index("vocals")].mean(0).cpu().numpy()
    # onde cada instrumento soa melhor (janela de 6 s mais forte, em segundos do trecho)
    sr = _demucs.samplerate
    melhor = {}
    jan = 6 * sr
    for i, n in enumerate(_demucs.sources):
        e = out[i].mean(0).pow(2).cpu().numpy()
        if len(e) > jan:
            # soma da energia em blocos de 0,5 s (16/11: antes era np.convolve com 22.050 pontos,
            # bilhoes de contas por faixa: ~10 min por musica. Blocos dao o mesmo numero em milissegundos)
            blk = sr // 2
            nb = len(e) // blk
            c = e[:nb * blk].reshape(nb, blk).sum(1)
            k = int(np.argmax(np.convolve(c, np.ones(12), mode="valid"))) if len(c) > 12 else 0
            melhor[n] = round(k * 0.5, 1)
    return rms, voc, sr, melhor


def medir_voz(voc, sr):
    import numpy as np
    import librosa
    y = librosa.resample(voc, orig_sr=sr, target_sr=16000)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=256)[0]
    if rms.max() < 1e-4:
        return None
    f0 = librosa.yin(y, fmin=70, fmax=900, sr=16000, frame_length=1024, hop_length=256)
    n = min(len(f0), len(rms))
    ok = (rms[:n] > rms.max() * 0.2) & (f0[:n] > 70) & (f0[:n] < 900)
    # Conservative voiced periodicity gate; YIN alone can assign F0 to noise.
    # No speaker ID or voice identity is inferred from this signal property.
    padded = np.pad(y, (512, 512))
    periodic = np.zeros(n, dtype=bool)
    for i in np.flatnonzero(ok):
        lag = int(round(16000 / float(f0[i])))
        frame = padded[i*256:i*256+1024]
        if len(frame) != 1024 or not 1 <= lag < len(frame)//2:
            continue
        left, right = frame[:-lag], frame[lag:]
        left, right = left - left.mean(), right - right.mean()
        den = float(np.linalg.norm(left) * np.linalg.norm(right))
        periodic[i] = den > 1e-10 and float(np.dot(left, right) / den) >= 0.72
    if ok.sum() < 20 or periodic.sum() < 20 or periodic.sum() / max(1, ok.sum()) < 0.70:
        return None
    ok = ok & periodic
    f = f0[:n][ok]
    st = 12 * np.log2(f / 440.0)
    med = float(np.median(f))
    # tecnica vocal: vibrato (oscilacao de 4-8 Hz do tom), voz soprosa x cheia (harmonicidade)
    vib_hz, vib_st = 0.0, 0.0
    try:
        # so dentro das notas: tira a linha da melodia (mediana de ~0,5 s) e os saltos
        # de nota/oitava (piloto 16/11 dava "12 semitons de vibrato", impossivel)
        from scipy.signal import medfilt
        base = medfilt(st, 31)
        stc = st - base
        ok = np.abs(stc) < 1.0
        fr = 16000 / 256.0
        if ok.sum() > 64:
            r = np.where(ok, stc, 0.0)
            esp = np.abs(np.fft.rfft(r * np.hanning(len(r))))
            fq = np.fft.rfftfreq(len(r), 1 / fr)
            m = (fq >= 4) & (fq <= 8)
            if m.any():
                vib_hz = float(fq[m][np.argmax(esp[m])])
                vib_st = float(2 * np.std(stc[ok]))
    except Exception:
        pass
    try:
        harm, perc = librosa.effects.hpss(y)
        hnr = float(10 * np.log10((harm ** 2).sum() / max(1e-9, ((y - harm) ** 2).sum())))
    except Exception:
        hnr = 0.0
    if vib_st < 0.3:
        vib_hz = 0.0  # do not report peak in an essentially stable pitch.
    return {"voz_hz": round(med, 1), "extensao_st": round(float(np.percentile(st, 90) - np.percentile(st, 10)), 1),
            "registro": "grave" if med < 165 else ("media" if med < 255 else "aguda"),
            "estabilidade": round(float(np.median(np.abs(np.diff(st)))), 3),
            "vibrato_hz": round(vib_hz, 1), "vibrato_st": round(vib_st, 2),
            "vibrato": "forte" if vib_st >= 0.6 else ("leve" if vib_st >= 0.3 else "sem"),
            "harmonicidade_db": round(hnr, 1), "timbre": "cheia" if hnr >= 8 else ("media" if hnr >= 3 else "soprosa")}


def analisar(caminho, ff):
    import librosa
    import dna_sonoro as DNA
    dur = librosa.get_duration(path=caminho)
    ini = max(0.0, dur / 2 - 15)
    trecho = os.path.join(TMP, "trecho.wav")
    r = subprocess.run([ff, "-y", "-v", "error", "-ss", str(ini), "-t", "30", "-i", caminho, "-ac", "2", "-ar", "44100", trecho],
                       capture_output=True)
    if r.returncode != 0 or not os.path.exists(trecho):
        raise RuntimeError("nao consegui ler o audio")
    d = DNA.dna(trecho, log=lambda *a: None)
    if d.get("erro"):
        raise RuntimeError(d["erro"])
    rms, voc, sr, melhor = separar(trecho)
    tot = sum(rms.values()) or 1e-9
    partes = {k: round(v / tot, 3) for k, v in rms.items()}
    voz = medir_voz(voc, sr) if partes.get("vocals", 0) >= 0.08 else None
    d["_melhor_trecho_s"] = {k: round(ini + v, 1) for k, v in melhor.items()}   # segundo da musica original
    return dur, d, partes, voz


def gravar(g, caminho, dur, d, partes, voz):
    nome = os.path.splitext(os.path.basename(caminho))[0][:120]
    fatos_med = {"duracao_s": round(dur, 1), "bpm": d.get("bpm"), "tom": d.get("tom"), "escala": d.get("escala"),
                 "energia": d.get("energia"), "lufs": d.get("lufs"), "brilho": d.get("brilho"), "naturalidade": d.get("naturalidade"),
                 "graves": d.get("graves"), "agudos": d.get("agudos"), "emocao": d.get("emocao"), "faixas": partes, "voz": voz,
                 "melhor_trecho_s": d.get("_melhor_trecho_s")}
    arq = g.no_arquivo(caminho, "musica do fone: " + nome)
    g.con.execute("UPDATE gep_nos SET fatos=json_patch(fatos, ?) WHERE id=?", (json.dumps({"medidas": fatos_med}, ensure_ascii=False), arq))
    padroes = ["bpm_" + faixa_bpm(float(d.get("bpm") or 0)), "energia_" + nivel(d.get("energia")),
               "brilho_" + nivel(d.get("brilho")), "emocao_" + str(d.get("emocao") or "neutra")]
    if d.get("tom") and d.get("tom") != "-":
        padroes.append("tom_{}_{}".format(d["tom"], d.get("escala") or ""))
    dominante = max(partes, key=partes.get)
    padroes.append("faixa_dominante_" + dominante)
    padroes.append("com_voz" if partes.get("vocals", 0) >= 0.12 else "instrumental")
    for inst, frac in partes.items():   # biblioteca de instrumentos: quem toca de verdade na musica
        if inst != "vocals" and frac >= 0.12:
            padroes.append("instrumento_" + inst)
    if voz:
        padroes.append("voz_" + voz["registro"])
        padroes.append("vibrato_" + voz.get("vibrato", "sem"))
        padroes.append("timbre_voz_" + voz.get("timbre", "media"))
        padroes.append("voz_extensao_" + ("ampla" if voz["extensao_st"] >= 12 else ("media" if voz["extensao_st"] >= 6 else "curta")))
    padroes = list(dict.fromkeys(padroes))   # sem repetido (repetido criava aresta do no para ele mesmo)
    nos = [arq, g.no("aprender_musica", "aprender com uma musica (separar, medir, guardar padroes)", tipo="acao", camada="musica")]
    for p in padroes:
        np_ = g.no("padrao_" + p, p.replace("_", " "), tipo="padrao", camada="musica")
        g.aresta(arq, np_, "exemplo_de", 1.0)
        nos.append(np_)
    ep = g.episodio(entrada=nome, saida_arquivo=None, nos=nos, origem="uso_programa")
    g.feedback(ep, 0.8, "musica da pasta do fone (o Douglas disse que sao as que ele gosta)", origem="douglas_feedback")


def main():
    import motor_voz as MV
    import orfeu_gep as OG
    ff = MV._ffmpeg()
    lista = [l.strip() for l in open(LISTA, encoding="utf-8") if l.strip()]
    prog = json.load(open(PROGRESSO, encoding="utf-8")) if os.path.exists(PROGRESSO) else {"feitas": [], "erros": {}}
    prog.setdefault("tentativas", {})
    # musica com erro volta a ser tentada ate 2 vezes (um erro passageiro nao a perde para sempre)
    desistidas = {c for c, n in prog["tentativas"].items() if n >= 2}
    feitas = set(prog["feitas"]) | desistidas
    falta = [c for c in lista if c not in feitas and os.path.exists(c)]
    print(time.strftime("%H:%M"), "musicas:", len(lista), "| ja feitas:", len(feitas), "| faltam:", len(falta), flush=True)
    for i in range(0, len(falta), LOTE):
        lote = falta[i:i + LOTE]
        pegar_trava("Orfeu aprendendo com musicas: lote {}-{} de {} (Demucs na GPU)".format(i + 1, i + len(lote), len(falta)))
        try:
            g = OG._gep()
            try:
                for c in lote:
                    try:
                        dur, d, partes, voz = analisar(c, ff)
                        gravar(g, c, dur, d, partes, voz)
                        prog["feitas"].append(c)
                    except Exception as e:
                        prog["erros"][c] = repr(e)[:200]
                        prog["tentativas"][c] = prog["tentativas"].get(c, 0) + 1
                    json.dump(prog, open(PROGRESSO, "w", encoding="utf-8"), ensure_ascii=False)
            finally:
                g.fechar()
        finally:
            soltar_trava()
        print(time.strftime("%H:%M"), "lote ok:", len(prog["feitas"]), "feitas,", len(prog["erros"]), "erros", flush=True)
        time.sleep(45)   # da a vez: outras conversas (HIPNO-LAB etc.) pegam a trava entre os lotes
    print("FIM", len(prog["feitas"]), "feitas,", len(prog["erros"]), "erros", flush=True)
    with open(FIM, "w", encoding="utf-8") as f:
        f.write("{} feitas, {} erros\n".format(len(prog["feitas"]), len(prog["erros"])))


if __name__ == "__main__":
    main()
