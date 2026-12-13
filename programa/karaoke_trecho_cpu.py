# -*- coding: utf-8 -*-
"""
karaoke_trecho_cpu.py - letra ACENDENDO (karaokê) no trecho original de cada música, no PROCESSADOR (07/12/2026).

Enquanto a placa de vídeo está ocupada por outros trabalhos, o ORFEU já prepara, música por música:
  - a voz separada do trecho (voz_original.wav: é a voz da cantora que os arquivos 2 e 3 usam);
  - as palavras com o tempo de cada uma, as linhas, as partes (verso/refrão) e a nota de cada palavra.
Remonta a galeria a cada 5 músicas. Retoma de onde parou. Quando o trabalho da placa rodar, ele refaz a estrutura
com a música inteira (mais precisa) por cima desta.
"""
import glob
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
os.chdir(AQUI)
import analise_musica as AN      # noqa: E402
import exercicios_musica as X    # noqa: E402


def main():
    itens = sorted(glob.glob(os.path.join(X.GAL, "[0-9][0-9][0-9]", "item.json")))
    feitas = 0
    for f in itens:
        it = json.load(open(f, encoding="utf-8"))
        pasta = os.path.dirname(f)
        if it.get("analise_original") or not it.get("original"):
            continue
        t = time.time()
        try:
            est = AN.estrutura(os.path.join(pasta, it["original"]), it.get("idioma") or None, dispositivo="cpu",
                               guardar_voz=(os.path.join(pasta, "voz_original.wav"), 0, 40))
            it = json.load(open(f, encoding="utf-8"))      # relê (o trabalho da placa pode ter mexido)
            if not it.get("analise_original"):
                it["analise_original"] = AN.janela(est, 0, est["duracao"])
                it["letra_tags"] = AN.letra_com_tags(it["analise_original"])
                it["analise_so_trecho"] = True
                json.dump(it, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            feitas += 1
            X.log(f"karaokê do trecho pronto: música {it['n']} ({round(time.time() - t)} s, {len(est['palavras'])} palavras)")
        except Exception as e:
            X.log("karaokê do trecho falhou", it.get("n"), repr(e)[:160])
        if feitas and feitas % 5 == 0:
            X.galeria()
            try:
                import subprocess
                subprocess.run([sys.executable, "-X", "utf8", r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\AVAL_ORFEU\montar_aval_orfeu.py"], capture_output=True, timeout=600)
            except Exception:
                pass
    X.galeria()


if __name__ == "__main__":
    main()
