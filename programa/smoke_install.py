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
    from ops_review_desktop_r5 import flags
    from rms_status_r5 import status as verified_rms
    from receipt_summary_r5 import summary as verified_receipt
    root=root_for().resolve()
    opted=flags(root)
    status=c.get("/api/r5/mineracao").get_json()
    # Match actual verified local metadata, including the honest unavailable state.
    rms,r6=verified_rms(root)
    for actual,verified in ((status["rms_checkpoint"],rms),(status["historical_r6"],r6),(status["technical_receipt"],verified_receipt(root))):
        assert actual["available"] is verified["available"]
        for field in ("complete_total","blocked","pending","total_short","unique_processed","verified_sha","completed_non_bmo"):
            if field in verified:
                assert actual[field]==verified[field],field
        if not verified["available"]:
            assert not actual.get("active",False) and "complete_total" not in actual and "unique_processed" not in actual
    assert c.get("/api/r5/settings").get_json()["data_root"]==str(root)
    ctrl=c.get("/api/rms-controle/status",base_url=base)
    if app.extensions.get("orfeu_rms_controller") is not None:
        assert ctrl.status_code==200
        v=ctrl.get_json()
        assert type(v["read_only"]) is bool and type(v["can_resume"]) is bool and type(v["can_pause"]) is bool
        if v["read_only"]:assert not v["can_resume"] and not v["can_pause"]
    else:assert ctrl.status_code==404
    dsp=c.get("/api/hybrid-dsp/status",base_url=base)
    if opted.get("hybrid_dsp") is True or os.getenv("ORFEU_HYBRID_DSP")=="1":
        assert dsp.status_code==200 and dsp.get_json()["new"]["spectral.v1"]
        caps=c.get("/api/r5/dsp-capabilities",base_url=base)
        assert caps.status_code==200
        if opted.get("hybrid_multiband") is True:assert caps.get_json()["multiband"]
    else:assert dsp.status_code==404
    speech=c.get("/api/r5/speech/capabilities",base_url=base)
    assert speech.status_code==200 and type(speech.get_json()["available"]) is bool and speech.get_json()["training"] is False
    sep=c.get("/api/hybrid-separation/status",base_url=base)
    if app.extensions.get("orfeu_separation_adapter") is not None:
        assert sep.status_code==200 and sep.get_json()["vad_local"] and sep.get_json()["demucs_local"]
    else:assert sep.status_code==404
    temporal=c.get("/api/r5/temporal/status",base_url=base)
    if opted.get("temporal_edit") is True:assert temporal.status_code==200 and temporal.get_json()["available"]
    else:assert temporal.status_code==404
    advanced=c.get("/api/edicao-avancada/capacidades",base_url=base)
    assert advanced.status_code==200 and advanced.get_json()["enabled"] is (opted.get("advanced_edit") is True)
    review=c.get("/api/biblioteca/revisao-local",base_url=base)
    assert review.status_code==(200 if opted.get("library_review") is True else 404)
    graph=c.post("/api/ops-production/status",base_url=base,headers={"Origin":base},json={})
    if opted.get("ops_cognitive") is True:
        assert graph.status_code==200
        evidence=graph.get_json()
        assert evidence["registered_contracts"]==9 and type(evidence["verified_receipts"]) is int and evidence["verified_receipts"]>=0
    else:assert graph.status_code==404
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
    assert lazy.status_code==200
    queue=lazy.get_json()
    assert queue['schema']=='orfeu-lazy-import/1' and queue['total']==sum(queue['counts'].values()) and type(queue['worker_live']) is bool
    assert c.post('/api/r44/lazy/command',base_url=base,json={'action':'start','confirmed':True}).status_code==403
    # Packed R47/R48 modules require byte-exact on-disk source data for pins.
    import mining_observations_r47 as r47
    import mining_observations_r48 as r48
    import analytics_r48
    analytics_r48.verify_r47()
    assert len(r47.PINS)==len(r48.PINS)==2
    import track_feedback_r49,track_refinement_r49,dsp_observation_graph
    assert app.extensions.get("r49_track_feedback") is not None
    assert c.get("/api/r49/track-feedback/status?source_sha=absent",base_url=base).status_code==422
    assert c.post("/api/r49/track-feedback/command",base_url=base,json={}).status_code==403
    r50=c.get('/api/r50/artist-groups/status',base_url=base)
    assert r50.status_code==200 and not r50.get_json()['weights_trained'] and r50.get_json()['model_state']=='abstain_model_unavailable'
    assert c.post('/api/r50/artist-groups/command',base_url=base,json={}).status_code==403
    cover=c.get('/api/r51/capas/status',base_url=base)
    assert cover.status_code==200 and cover.get_json()['metadata_only_list'] is True and cover.get_json()['manual_preserved'] is True
    assert c.post('/api/r51/capas/extrair',base_url=base,json={}).status_code==403
    assert app.extensions.get('r51_covers') is not None
    batch=c.get('/api/r52/mining-batch/status',base_url=base)
    assert batch.status_code==200 and batch.get_json()['review_optional'] is True and not batch.get_json()['weights_trained'] and not batch.get_json()['worker_live']
    assert c.post('/api/r52/mining-batch/command',base_url=base,json={}).status_code==403
    if kn["state"]=="knowledge_registered":
        assert kn["dsp_observations"]["weights_trained"] is False
    from native_window_r5 import NativeOrfeuApi
    assert callable(NativeOrfeuApi().select_lazy_import_sources)
    print("ORFEU: 24 rotas legadas/visuais e contratos R47-R49 pinados, recibos e fila read-only verificados; sem audio.")
if __name__=="__main__":main()
