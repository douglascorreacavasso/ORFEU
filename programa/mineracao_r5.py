"""R5 visual mining/review adapter. Existing engine status only, no new training."""
import hashlib,json,math,os,pathlib,re,threading,time
from flask import request,jsonify
LOCK=threading.Lock()
def register(app,data,qa=False):
    data=pathlib.Path(data);path=data/'revisoes-r5.json';out=data/'gerados'
    def native_status():
        response=app.view_functions['treino_status']()
        return response.get_json()
    def records(s):
        result=[]
        for x in s.get('resultados',[]):
            if not isinstance(x,dict):continue
            name=str(x.get('nome') or 'Sem nome')[:240];ref=str(x.get('referencia') or '')
            # Stable record identity without exposing absolute paths.
            ident=hashlib.sha256((str(x.get('pasta',''))+'\0'+name+'\0'+ref).encode('utf8')).hexdigest()
            audio=None
            if ref and pathlib.Path(ref).name==ref and re.fullmatch(r'[^/\\]+\.(wav|mp3|flac|ogg|opus|m4a)',ref,re.I):
                p=(out/ref).resolve()
                if p.is_relative_to(out.resolve()) and p.is_file():audio='/gerados/'+ref
            bpm=x.get('bpm');bpm=bpm if type(bpm) in (float,int) and math.isfinite(bpm) and 0<bpm<=1000 else None
            dur=x.get('duracao');dur=dur if type(dur) in (float,int) and math.isfinite(dur) and dur>=0 else None
            result.append({'id':ident,'name':name,'state':str(x.get('estado','desconhecido')),'reference_audio':audio,'bpm':bpm,'duration':dur,'style':str(x.get('estilo') or '')[:100],'qa_fixture':qa and bool(x.get('qa_fixture'))})
        return result
    def reviews():
        if not path.is_file():return {}
        return json.loads(path.read_text(encoding='utf8'))
    @app.get('/api/r5/mineracao')
    def r5_mining():
        s=native_status();jobs=app.view_functions['fila_listar']().get_json().get('jobs',[])
        clean=[]
        for j in jobs:
            if not isinstance(j,dict):continue
            p=j.get('progresso')
            clean.append({'id':str(j.get('id','')),'name':str(j.get('nome',''))[:240],'state':str(j.get('estado','')),'percent':p if type(p) in (int,float) and 0<=p<=100 else None,'message':str(j.get('mensagem',''))[:240]})
        from receipt_summary_r5 import summary
        from rms_status_r5 import status as technical_status
        rms,r6=technical_status(data)
        from rms_long_status_r12 import statuses as long_status
        long=long_status(data)
        pct=s.get('percentual');return jsonify({'technical_receipt':summary(data),'rms_checkpoint':rms,'rms_long_a_checkpoint':long['A'],'rms_long_b_checkpoint':long['B'],'historical_r6':r6,'training':{'state':s.get('estado'),'stage':s.get('etapa'),'current':s.get('atual'),'total':s.get('total'),'processed':s.get('processados'),'percent':pct if type(pct) in (int,float) and 0<=pct<=100 else None,'success':s.get('sucessos'),'failures':s.get('falhas')},'records':records(s),'technical_jobs':clean,'reviews':reviews(),'qa_fixture':qa,'scope':'native read-only status; no inferred percent per song or voice identity'})
    @app.post('/api/r5/revisao')
    def r5_review():
        if request.content_length is None or request.content_length>16384:return jsonify(error='size'),413
        if request.headers.get('Origin') not in (None,request.host_url.rstrip('/')):return jsonify(error='origin'),403
        x=request.get_json(silent=True)
        if not isinstance(x,dict) or set(x)!={'id','decision','note'} or x.get('decision')!='decidir_depois' or not isinstance(x.get('note'),str) or len(x['note'])>1000:return jsonify(error='Somente revisão consultiva; vinculação não homologada'),400
        if not any(r['id']==x['id'] for r in records(native_status())):return jsonify(error='Registro não encontrado'),404
        with LOCK:
            d=reviews();d[x['id']]={'decision':x['decision'],'note':x['note'],'saved_at':time.time(),'learning_written':False}
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False),encoding='utf8');os.replace(tmp,path)
        return jsonify(saved=True,learning_written=False,scope='review draft only')
    if qa:
        @app.post('/api/r5/qa/fila')
        def r5_qa_queue():
            from fila import enfileirar
            # Actual queue callback with synthetic bounded work; never audio.
            def job(ctx):
                for p in (20,55,85):
                    ctx.checar_cancelamento();ctx.progresso(p,'QA sintético / sem áudio');time.sleep(1.0)
                return {'qa':True,'audio':False}
            return jsonify(qa=True,job_id=enfileirar('QA sintético (sem mídia)',job))
