# -*- coding: utf-8 -*-
"""
runners/musicgen_run.py — roda DENTRO da venv isolada do MusicGen (py3.11).
Recebe os parametros em JSON (argv[1]) e gera um WAV de musica instrumental.
Imprime, na ULTIMA linha, um JSON com o resultado (o backend le so essa linha).

Uso (o app faz isso via motor_isolado.rodar):
    python musicgen_run.py '{"prompt":"lofi hip hop chill","duracao":8,"saida":"C:/.../gerados/x.wav"}'

Modo teste (so prova a ponte, sem baixar o modelo):
    python musicgen_run.py '{"selftest":true}'
"""
import os
import sys
import json


def _resp(ok, arquivo="", erro=""):
    print(json.dumps({"ok": ok, "arquivo": arquivo, "erro": erro}), flush=True)
    sys.exit(0 if ok else 1)


def main():
    try:
        args = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    except Exception as e:
        _resp(False, erro="parametros invalidos: {}".format(e))

    # ponte-check: confirma que o motor carrega, sem baixar modelo (rapido)
    if args.get("selftest"):
        try:
            from audiocraft.models import MusicGen  # noqa
            _resp(True, arquivo="selftest: audiocraft importa")
        except Exception as e:
            _resp(False, erro="audiocraft nao importa: {}".format(e))

    prompt = (args.get("prompt") or "").strip()
    saida = args.get("saida") or ""
    if not prompt or not saida:
        _resp(False, erro="faltou 'prompt' ou 'saida'.")
    dur = float(args.get("duracao", 8))
    modelo = args.get("modelo", "facebook/musicgen-small")

    try:
        import torch
        from audiocraft.models import MusicGen
        from audiocraft.data.audio import audio_write
    except Exception as e:
        _resp(False, erro="motor nao carrega: {}".format(e))

    try:
        model = MusicGen.get_pretrained(modelo)   # baixa o modelo na 1a vez (~2GB)
        model.set_generation_params(duration=max(1.0, min(30.0, dur)))
        with torch.no_grad():
            wav = model.generate([prompt])
        # audio_write acrescenta .wav sozinho, entao tiramos a extensao da base
        base = saida[:-4] if saida.lower().endswith(".wav") else saida
        os.makedirs(os.path.dirname(base) or ".", exist_ok=True)
        audio_write(base, wav[0].cpu(), model.sample_rate, strategy="loudness")
        final = base + ".wav"
        if not os.path.exists(final):
            _resp(False, erro="o motor rodou mas nao salvou o arquivo.")
        _resp(True, arquivo=final)
    except Exception as e:
        _resp(False, erro="falha na geracao: {}".format(e))


if __name__ == "__main__":
    main()
