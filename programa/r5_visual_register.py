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
        return jsonify({'data_root':str(root.resolve()),'generated_root':str((root/'gerados').resolve()),'app_root':str(__import__('pathlib').Path(__file__).resolve().parent),'paths':{k:str((root/k).resolve()) for k in ('dados_aprendizado','gerados','uploads','processed','vozes_clonadas')},'config':{k:conf.get(k) for k in ('qualidade','formato_padrao','previa_ao_vivo','motores_off')},'active':sum(x.get('estado') in ('rodando','fila') for x in jobs),'backups':len(backup_items),'backup_items':backup_items,'resource':resource,'preview':qa or os.getenv('ORFEU_R5_PREVIEW')=='1','scope':'current authorized local root'})
    app.extensions['r5_visual_registered']=True
