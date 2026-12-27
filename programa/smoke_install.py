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
    from r5_visual_register import register_visual
    register_visual(app)
    c=app.test_client()
    for url in ("/","/web/arranjo.js","/web/midi_studio.js","/web/loops_studio.js","/api/loops/catalogo","/web/smr_studio.js","/api/smr/catalogo","/api/smr/projeto","/api/biblioteca/lixeira","/api/backup/listar","/api/projetos","/api/projetos/estado","/web/projetos_ui.js","/api/treino/matriz/resumo","/api/treino/status","/api/arranjo/projetos","/api/arranjo/fx_catalogo","/api/midi_studio/patches","/api/biblioteca","/api/qualidade/historico","/api/r5/catalogo","/api/r5/mineracao","/api/r5/settings","/api/roteiro_draft"):
        response=c.get(url)
        if response.status_code!=200:raise RuntimeError(f"{url}: HTTP {response.status_code}")
        response.close()
    from data_root import root_for
    import os
    base="http://127.0.0.1"
    status=c.get("/api/r5/mineracao").get_json()
    assert status["rms_checkpoint"]["available"] and status["rms_checkpoint"]["state"]=="paused" and status["rms_checkpoint"]["complete_total"]==1280 and status["rms_checkpoint"]["blocked"]==1
    assert status["technical_receipt"]["unique_processed"]==2171 and status["historical_r6"]["completed_non_bmo"]==65
    assert not status["rms_checkpoint"]["active"]
    assert c.get("/api/r5/settings").get_json()["data_root"]==str(root_for().resolve())
    ctrl=c.get("/api/rms-controle/status",base_url=base).get_json()
    assert ctrl["read_only"] and not ctrl["can_resume"] and not ctrl["can_pause"] and ctrl["done"]==1280 and ctrl["blocked"]==1 and ctrl["pending"]==665
    assert c.get("/api/hybrid-dsp/status",base_url=base).get_json()["new"]["spectral.v1"]
    assert c.get("/api/r5/dsp-capabilities",base_url=base).get_json()["multiband"]
    assert c.get("/api/r5/speech/capabilities",base_url=base).get_json()["available"]
    sep=c.get("/api/hybrid-separation/status",base_url=base).get_json()
    assert sep["vad_local"] and sep["demucs_local"]
    assert c.get("/api/r5/temporal/status",base_url=base).get_json()["available"]
    assert c.get("/api/edicao-avancada/capacidades",base_url=base).status_code==200
    assert c.get("/api/biblioteca/revisao-local",base_url=base).status_code==200
    graph=c.post("/api/ops-production/status",base_url=base,headers={"Origin":base},json={}).get_json()
    assert graph["registered_contracts"]==9 and graph["model_state"]=="untrained" and graph["verified_receipts"]==0
    assert c.get("/api/ops-cognitive/panel",base_url=base).status_code==404
    banks=c.get("/api/r32/banks/status",base_url=base).get_json()
    assert banks["weights_trained"] is False and banks["learned_voices"]==banks["learned_instruments"]==0
    qa=c.get("/api/r32/voice/quality/status",base_url=base).get_json()
    assert qa["adapter_pinned"] and not qa["certified"]
    rev=c.get("/api/r33/review",base_url=base).get_json()
    assert isinstance(rev["sources"],list) and isinstance(rev["profiles"],list)
    kn=c.get("/api/r35/knowledge/audio",base_url=base).get_json()
    assert kn["state"] in ("missing","knowledge_registered")
    pro=c.get("/api/r35/prosody/status",base_url=base).get_json()
    assert pro["available"] and not pro["weights_trained"]
    lazy=c.get('/api/r44/lazy/status',base_url=base)
    assert lazy.status_code==200 and lazy.get_json()['total']==0 and lazy.get_json()['worker_live'] is False
    assert c.post('/api/r44/lazy/command',base_url=base,json={'action':'start','confirmed':True}).status_code==403
    from native_window_r5 import NativeOrfeuApi
    assert callable(NativeOrfeuApi().select_lazy_import_sources)
    print("ORFEU: 24 rotas legadas e visuais, 9 contratos graph reais sem treino, capabilities DSP/temporal/speech/separation/RMS read-only verificadas; sem audio.")
if __name__=="__main__":main()
