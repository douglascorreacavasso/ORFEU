# -*- coding: utf-8 -*-
"""
karaoke_galeria.py - legenda de KARAOKE para a galeria dos exercicios (30/11/2026, pedido do doug).

Para cada musica da galeria (original + voz clonada + outros instrumentos + traduzida):
separa a voz e le, palavra por palavra, O QUE FOI CANTADO e EM QUE MOMENTO (leitor de fora, faster-whisper,
com tempo de cada palavra). A galeria acende cada palavra no tempo da musica, para o doug conferir a pronuncia
(principalmente o ingles) e se a letra e a mesma nas versoes.
Respeita a trava de processo pesado; faz no maximo POR_RODADA musicas por vez; retoma de onde parou.
Uso: python karaoke_galeria.py
"""
import glob
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE")
os.chdir(AQUI)
import exercicios_musica as X  # noqa: E402

POR_RODADA = 25


def palavras_cantadas(cam, idioma):
    import aud_base as A
    tmp = cam + ".voz_kar.wav"
    X.separar_voz(cam, tmp)
    try:
        segs, _ = A.whisper().transcribe(tmp, language=idioma, beam_size=1, vad_filter=True, word_timestamps=True)
        out = []
        for s in segs:
            for w in (s.words or []):
                out.append([round(float(w.start), 2), round(float(w.end), 2), w.word.strip()])
        return out
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main():
    itens = sorted(glob.glob(os.path.join(X.GAL, "[0-9][0-9][0-9]", "item.json")))
    falta = []
    for f in itens:
        it = json.load(open(f, encoding="utf-8"))
        pend = []
        if it.get("original") and not it.get("karaoke_original"):
            pend.append(("original", os.path.join(os.path.dirname(f), it["original"]), it.get("idioma") or "pt"))
        for k in ("ex1", "ex2", "ex3", "ex4"):
            e = it.get(k, {})
            if e.get("arquivo") and not e.get("karaoke"):
                idi = e.get("idioma") if k == "ex3" else it.get("idioma")
                pend.append((k, os.path.join(os.path.dirname(f), e["arquivo"]), idi or "pt"))
        if pend:
            falta.append((f, pend))
    X.log(f"karaoke: {len(falta)} musicas com legenda faltando")
    if not falta:
        open(os.path.join(X.GAL, "KARAOKE_FIM.txt"), "w").write(time.strftime("%Y-%m-%d %H:%M"))
        return
    X.pegar_trava()
    try:
        for f, pend in falta[:POR_RODADA]:
            it = json.load(open(f, encoding="utf-8"))
            for chave, cam, idi in pend:
                if not os.path.exists(cam):
                    continue
                try:
                    pal = palavras_cantadas(cam, idi)
                except Exception as e:
                    X.log("karaoke falhou", f, chave, repr(e)[:120])
                    continue
                if chave == "original":
                    it["karaoke_original"] = pal
                else:
                    it[chave]["karaoke"] = pal
            json.dump(it, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            X.log(f"karaoke pronto: musica {it['n']}")
    finally:
        X.soltar_trava()
    X.galeria()
    if len(falta) <= POR_RODADA:
        open(os.path.join(X.GAL, "KARAOKE_FIM.txt"), "w").write(time.strftime("%Y-%m-%d %H:%M"))


if __name__ == "__main__":
    main()
