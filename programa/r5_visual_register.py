"""Additive R5 visual routes; existing backend is not replaced."""
from flask import jsonify
from data_root import root_for
from roteiro_draft_r5 import register as register_roteiro
from mineracao_r5 import register as register_mineracao
from catalogo_r5 import register as register_catalogo

def register_visual(app, qa=False):
    if app.extensions.get('r5_visual_registered'):return
    root=root_for()
    register_roteiro(app,root)
    register_mineracao(app,root,qa=qa)
    register_catalogo(app,root)
    from rms_incremental_r13 import register as register_incremental
    from backend import MV
    register_incremental(app,root,MV._ffmpeg)
    @app.get('/api/r5/settings')
    def r5_settings():
        from backend import CFG,FILA
        from recuperacao_local import listar
        import os,time
        conf=CFG.obter()
        jobs=FILA.listar() if FILA else []
        resource=None
        try:
            import psutil
            vm=psutil.virtual_memory()
            resource={'cpu_percent':round(psutil.cpu_percent(interval=.1),1),'ram_percent':round(vm.percent,1),'available_gib':round(vm.available/2**30,2),'sampled_at':time.time(),'gpu_percent':None}
        except Exception:pass
        backup_items=[{'name':x['nome'],'bytes':x['bytes'],'integrity':'not verified in list'} for x in listar(root)]
        from mining_storage import status as mining_storage_status
        return jsonify({'mining_storage':mining_storage_status(root),'data_root':str(root.resolve()),'generated_root':str((root/'gerados').resolve()),'app_root':str(__import__('pathlib').Path(__file__).resolve().parent),'paths':{k:str((root/k).resolve()) for k in ('dados_aprendizado','gerados','uploads','processed','vozes_clonadas')},'config':{k:conf.get(k) for k in ('qualidade','formato_padrao','previa_ao_vivo','motores_off')},'active':sum(x.get('estado') in ('rodando','fila') for x in jobs),'backups':len(backup_items),'backup_items':backup_items,'resource':resource,'preview':qa or os.getenv('ORFEU_R5_PREVIEW')=='1','scope':'current authorized local root'})
    from hybrid_desktop_r5 import register_desktop
    register_desktop(app,root)
    from mining_pipeline_r15 import register as register_mining_pipeline
    register_mining_pipeline(app,root,MV._ffmpeg)
    from lazy_import_r44 import register as register_lazy_import
    register_lazy_import(app,root,MV._ffmpeg)
    from hybrid_speech_bridge_r5 import register_speech
    register_speech(app,root)
    from voice_reference_r27 import register as register_voice_reference
    register_voice_reference(app,root,MV._ffmpeg)
    from voice_tri_r30 import register as register_voice_tri
    register_voice_tri(app)
    from native_quality_r32 import registrar as register_motriz_quality
    register_motriz_quality(app,root)
    from audio_knowledge_r35 import register as register_audio_knowledge
    register_audio_knowledge(app,root)
    from audio_prosody_r35 import register as register_prosody
    register_prosody(app,root,MV._ffmpeg)
    from spectrum_layers_r36 import register as register_spectrum
    register_spectrum(app,root,MV._ffmpeg)
    from emotion_bank_r37 import register as register_emotion_bank
    register_emotion_bank(app,root)
    from ops_review_desktop_r5 import register_ops_review
    register_ops_review(app,root)
    from ops_review_desktop_r5 import flags
    from edicao_avancada_r9 import registrar as registrar_edicao
    import arranjo,smr_studio
    registrar_edicao(app,root/"gerados",enabled=flags(root).get("advanced_edit") is True,legacy_locks=(arranjo.RENDER_LOCK,smr_studio.LOCK))
    from temporal_desktop_r5 import register_temporal_desktop
    register_temporal_desktop(app,root)
    from rms_control_desktop_r5 import register_rms_desktop
    register_rms_desktop(app,root)
    from artist_grouping_r50 import register as register_artist_grouping
    register_artist_grouping(app,root)
    from mining_batch_r52 import register as register_batch
    register_batch(app,root,app.extensions['r15_pipeline'])
    from biblioteca_r53 import register as register_biblioteca_r53
    register_biblioteca_r53(app,root,MV._ffmpeg)
    app.extensions['r5_visual_registered']=True

