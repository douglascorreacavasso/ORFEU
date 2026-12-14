# -*- coding: utf-8 -*-
"""
runners/openvoice_run.py — roda DENTRO da venv isolada do OpenVoice (py3.10).
CLONAGEM POR CONVERSAO DE TIMBRE: recebe um audio-base (fala qualquer, ex.: do
Piper do ORFEU) e um audio-referencia (a voz-alvo), e reescreve o timbre do base
pra soar como a referencia. NAO precisa de token nem aceitar licenca.

args (JSON em argv[1]):
  {"base": "<wav falado>", "referencia": "<wav da voz alvo>", "saida": "<wav>"}
  {"selftest": true}   -> so confere que carrega

Imprime, na ULTIMA linha, {"ok":bool,"arquivo":...,"erro":...}.
Os checkpoints do conversor sao baixados 1x da Hugging Face (repo aberto).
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

    if args.get("selftest"):
        try:
            from openvoice.api import ToneColorConverter  # noqa
            from openvoice import se_extractor  # noqa
            _resp(True, arquivo="selftest: openvoice importa")
        except Exception as e:
            _resp(False, erro="openvoice nao importa: {}".format(e))

    base = args.get("base") or ""
    ref = args.get("referencia") or ""
    saida = args.get("saida") or ""
    if not (base and ref and saida):
        _resp(False, erro="faltou 'base', 'referencia' ou 'saida'.")
    if not os.path.exists(base) or not os.path.exists(ref):
        _resp(False, erro="audio base ou referencia nao encontrado.")

    try:
        import torch
        from huggingface_hub import snapshot_download
        from openvoice.api import ToneColorConverter
        from openvoice import se_extractor
    except Exception as e:
        _resp(False, erro="motor nao carrega: {}".format(e))

    device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        # checkpoint do conversor (repo ABERTO, sem token) — baixa 1x e cacheia
        ck = snapshot_download(repo_id="myshell-ai/OpenVoiceV2",
                               allow_patterns=["converter/*"])
        conv = os.path.join(ck, "converter")
        tone = ToneColorConverter(os.path.join(conv, "config.json"), device=device)
        tone.load_ckpt(os.path.join(conv, "checkpoint.pth"))
    except Exception as e:
        _resp(False, erro="falha ao preparar o conversor: {}".format(e))

    # O se_extractor tem 2 problemas no ambiente isolado (CPU):
    #  1) vad=True usa silero via torch.hub, que quebra por versao.
    #  2) vad=False cria o WhisperModel com device="cuda" FIXO -> falha em CPU.
    # Corrigimos pre-criando o modelo whisper em CPU e usando o caminho whisper.
    try:
        from faster_whisper import WhisperModel
        se_extractor.model = WhisperModel("base", device="cpu", compute_type="int8")
    except Exception as e:
        _resp(False, erro="nao preparei o whisper (CPU): {}".format(e))

    try:
        # assinatura de voz do base e da referencia (segmentacao por whisper CPU)
        src_se, _ = se_extractor.get_se(base, tone, vad=False)
        tgt_se, _ = se_extractor.get_se(ref, tone, vad=False)
        os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
        tone.convert(audio_src_path=base, src_se=src_se, tgt_se=tgt_se,
                     output_path=saida, tau=0.3, message="@ORFEU")
        if not os.path.exists(saida):
            _resp(False, erro="o motor rodou mas nao salvou o arquivo.")
        _resp(True, arquivo=saida)
    except Exception as e:
        _resp(False, erro="falha na conversao de timbre: {}".format(e))


if __name__ == "__main__":
    main()
