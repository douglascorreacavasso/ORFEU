"""R5 isolated draft contract. No audio generation, GEP, learning or production."""
import json, os, pathlib, math, re, threading
from flask import request, jsonify
LOCK=threading.Lock()
def validate(x):
    if not isinstance(x,dict) or set(x)!={'schema','title','voices','segments','profile','automatic','learn_intent'} or x['schema']!=1: raise ValueError('schema')
    def bounded(v,n):return isinstance(v,str) and len(v)<=n
    if not bounded(x['title'],120) or not bounded(x['profile'],80) or type(x['automatic']) is not bool or type(x['learn_intent']) is not bool:raise ValueError('metadata')
    if not isinstance(x['voices'],list) or not 1<=len(x['voices'])<=32:raise ValueError('voices')
    ids=[]
    for v in x['voices']:
        if not isinstance(v,dict) or set(v)!={'id','name'} or not re.fullmatch(r'V[1-9][0-9]?',str(v['id'])) or not bounded(v['name'],100):raise ValueError('voice')
        ids.append(v['id'])
    if len(ids)!=len(set(ids)):raise ValueError('duplicate voices')
    if not isinstance(x['segments'],list) or len(x['segments'])>500:raise ValueError('segments')
    segids=[]
    for s in x['segments']:
        if not isinstance(s,dict) or set(s)!={'id','text','voices','start','end','marks'} or not re.fullmatch(r's[0-9]+',str(s['id'])) or not bounded(s['text'],8000):raise ValueError('segment')
        segids.append(s['id'])
        if not isinstance(s['voices'],list) or not s['voices'] or len(s['voices'])!=len(set(s['voices'])) or not set(s['voices'])<=set(ids):raise ValueError('segment voice')
        for n in (s['start'],s['end']):
            if type(n) not in (float,int) or not math.isfinite(n) or not 0<=n<=86400:raise ValueError('time')
        if s['start']>=s['end']:raise ValueError('time order')
        if not isinstance(s['marks'],list) or len(s['marks'])>100:raise ValueError('marks')
        for m in s['marks']:
            if not isinstance(m,dict) or set(m)!={'kind','value','from','to'} or m['kind'] not in ('pausa','pronuncia','tom','volume','emocao','direcao') or not bounded(m['value'],600):raise ValueError('mark')
            if type(m['from']) is not int or type(m['to']) is not int or not 0<=m['from']<=m['to']<=len(s['text']):raise ValueError('mark range')
    if len(segids)!=len(set(segids)):raise ValueError('duplicate segment')
    return x
def register(app,data):
    path=pathlib.Path(data)/'roteiro-draft-r5.json'
    @app.route('/api/roteiro_draft',methods=['GET','POST'])
    def roteiro():
        if request.method=='GET':
            with LOCK:
                if not path.exists():return jsonify({'draft':None,'scope':'isolated'})
                return jsonify({'draft':validate(json.loads(path.read_text(encoding='utf8'))),'scope':'isolated'})
        if request.content_length is None or request.content_length>1024*1024:return jsonify({'error':'size'}),413
        if request.headers.get('Origin') not in (None,request.host_url.rstrip('/')):return jsonify({'error':'origin'}),403
        try:value=validate(request.get_json(force=False,silent=False))
        except Exception:return jsonify({'error':'invalid draft'}),400
        with LOCK:
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf8');os.replace(tmp,path)
        return jsonify({'saved':True,'scope':'isolated','learning_written':False,'audio_generated':False})