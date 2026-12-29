# -*- coding: utf-8 -*-
"""Processo de fala, rodado pelo Python que tem os motores de voz (fora do programa instalado).

Fica aberto enquanto há pedidos: uma linha JSON entra, uma linha JSON sai. Sem internet e sem treinar nada.
"""
import json
import os
import sys
import wave
from pathlib import Path


def principal():
    saida = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)                      # as bibliotecas escrevem avisos na saída comum; a resposta vai limpa
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", PYTHONNOUSERSITE="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    try:
        import psutil
        p = psutil.Process()
        p.nice(getattr(psutil, "BELOW_NORMAL_PRIORITY_CLASS", 10))
        livre = lambda: psutil.virtual_memory().available
    except ImportError:
        livre = lambda: 1 << 40
    pipers, xtts, latentes = {}, {}, {}

    def piper(d):
        from piper import PiperVoice, SynthesisConfig
        if d["modelo"] not in pipers:
            pipers[d["modelo"]] = PiperVoice.load(d["modelo"], use_cuda=False)
        cfg = SynthesisConfig(length_scale=d["duracao"], noise_scale=d["ruido"], noise_w_scale=d["ruido"], normalize_audio=True)
        with wave.open(d["saida"], "wb") as w:
            pipers[d["modelo"]].synthesize_wav(d["texto"], w, syn_config=cfg)

    def clonada(d):
        import numpy as np
        import torch
        if not xtts:
            cuda = torch.cuda.is_available() and torch.cuda.mem_get_info(0)[0] >= 4 * 2 ** 30
            if livre() < (4 if cuda else 6) * 2 ** 30:
                raise MemoryError("Pouca memória livre para esta voz agora. Feche outros programas ou espere a mineração pausar.")
            pasta = Path(d["modelo"])
            os.environ["TTS_HOME"] = str(pasta.parent.parent)
            from TTS.api import TTS
            t = TTS(model_path=str(pasta), config_path=str(pasta / "config.json"), progress_bar=False).to("cuda:0" if cuda else "cpu")
            xtts["m"] = t.synthesizer.tts_model
        m = xtts["m"]
        with torch.inference_mode():
            k = json.dumps([d.get("pessoa"), d.get("refs")])
            if k not in latentes:
                if d.get("refs"):
                    latentes[k] = m.get_conditioning_latents(audio_path=d["refs"])
                else:
                    prontas = m.speaker_manager.speakers
                    if d["pessoa"] not in prontas:
                        raise ValueError("Esta voz pronta não existe no motor instalado.")
                    latentes[k] = tuple(prontas[d["pessoa"]].values())
            c, e = latentes[k]
            r = m.inference(d["texto"], d["idioma"], c, e, temperature=.65, length_penalty=1., repetition_penalty=5., top_k=50, top_p=.85, speed=d["ritmo"], enable_text_splitting=True)
        x = np.asarray(r["wav"], dtype=np.float32).reshape(-1)
        with wave.open(d["saida"], "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())

    for linha in sys.stdin.buffer:
        try:
            d = json.loads(linha)
            {"piper": piper, "xtts": clonada}[d["motor"]](d)
            r = {"ok": True}
        except Exception as e:
            r = {"ok": False, "tipo": type(e).__name__, "erro": str(e)[:300]}
        saida.write(json.dumps(r) + "\n")
        saida.flush()


if __name__ == "__main__":
    principal()
