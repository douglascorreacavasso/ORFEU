"""Verificação de instalação sem inferência nem download de pesos."""
import importlib
import json
import subprocess
import sys
from pathlib import Path

def main():
    for mod in ("flask","numpy","soundfile","imageio_ffmpeg","librosa","psutil","webview","mido","arranjo","warp_musical","midi_studio","sintetizador","efeitos_arranjo","loops_studio","triagem_clonagem","retentativas_clonagem","smr_studio","backup_local","recuperacao_local","portabilidade"):
        importlib.import_module(mod)
    import imageio_ffmpeg
    r=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-filters"],capture_output=True,text=True,timeout=30,check=True)
    for f in ("atempo","alimiter","loudnorm","ebur128","dynaudnorm"):
        if f not in r.stdout:raise RuntimeError("FFmpeg sem filtro "+f)
    from backend import app
    c=app.test_client()
    for url in ("/","/web/arranjo.js","/web/midi_studio.js","/web/loops_studio.js","/api/loops/catalogo","/web/smr_studio.js","/api/smr/catalogo","/api/smr/projeto","/api/biblioteca/lixeira","/api/backup/listar","/api/projetos","/api/projetos/estado","/web/projetos_ui.js","/api/treino/matriz/resumo","/api/treino/status","/api/arranjo/projetos","/api/arranjo/fx_catalogo","/api/midi_studio/patches","/api/biblioteca","/api/qualidade/historico"):
        response=c.get(url)
        if response.status_code!=200:raise RuntimeError(f"{url}: HTTP {response.status_code}")
        response.close()
    response=c.post("/api/midi_studio/exportar",json={"notas":[{"inicio":0,"duracao":480,"nota":60}]})
    if response.status_code!=200 or not response.data.startswith(b"MThd"):
        raise RuntimeError("Exportação MIDI falhou.")
    response.close()
    from triagem_neural import consultar
    from grafo_vozes import features
    import numpy as np
    import wave
    import tempfile
    from pathlib import Path
    y=.1*np.sin(2*np.pi*240*np.arange(16000)/16000.)
    f=features(y.astype(np.float32))
    assert f
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"sintetico.wav"
        with wave.open(str(p),"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes((y*32767).astype("<i2").tobytes())
        resultado=consultar(p)
        assert resultado["modelo"]=="orfeu.mlp-audio-triagem.v1" and not resultado["aplicou_efeito"]
    assert c.post("/api/qualidade/triagem-neural",json={}).status_code==400
    print("ORFEU: extrator do grafo e inferência neural consultiva aprovados em áudio sintético.")
    from midi_studio import sintetizar
    y,meta=sintetizar({"notas":[{"inicio":0,"duracao":480,"nota":69}]})
    assert len(y)==24000 and meta["taxa_hz"]==48000
    from sintetizador import sintetizar as synth
    from midi_studio import validar
    y,meta=synth(validar({"notas":[{"inicio":0,"duracao":480,"nota":69}]}),{})
    assert y.shape==(28800,2)
    import efeitos_arranjo as fx
    z=fx.cadeia(y.copy(),fx.validar_cadeia([{"tipo":"limiter","params":{"ceiling_db":-6}}],set()))
    assert z.shape==y.shape
    from loops_studio import renderizar
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        pads=[{"passos":[127]+[0]*15}]+[{"passos":[0]*16} for _ in range(5)]
        loop,meta=renderizar(imageio_ffmpeg.get_ffmpeg_exe(),tmp,{"pads":pads})
        assert loop.shape==(96000,2) and meta["hits"]==1
    print("ORFEU: núcleo, backend, FFmpeg, MIDI, sintetizador, FX e loops verificados.")
if __name__=="__main__":
    main()
