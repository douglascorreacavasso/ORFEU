from mining_storage import generated
"""R5 candidate display-name and image-cover overlay, isolated data root only."""
import hashlib,json,math,os,pathlib,re,threading,io,secrets,time
from flask import request,jsonify
from PIL import Image
LOCK=threading.RLock()
def register(app,data):
    data=pathlib.Path(data);output=data/'gerados';db=data/'catalogo-visual-r5.json'
    from embedded_cover_r51 import CoverStore
    cover_store=CoverStore(data);cover_token=secrets.token_hex(32);app.extensions['r51_covers']=cover_store
    def load():
        if not db.exists():return {'aliases':{},'covers':{},'favorites':{},'images':{}}
        return json.loads(db.read_text(encoding='utf8'))
    def save(d):
        tmp=db.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False),encoding='utf8');os.replace(tmp,db)
    def key(prefix,x):return prefix+hashlib.sha256(str(x).encode('utf8')).hexdigest()[:32]
    def get_view(route):
        rule=next((r for r in app.url_map.iter_rules() if r.rule==route and 'GET' in r.methods),None)
        if not rule:return {}
        resp=app.view_functions[rule.endpoint]()
        return resp.get_json() or {}
    def img_url(u):
        if not isinstance(u,str) or not re.fullmatch(r'/gerados/[^/\\?]+\.(png|jpg|jpeg|webp)',u,re.I):return False
        p=(output/pathlib.Path(u).name).resolve()
        return p.is_relative_to(output.resolve()) and p.is_file()
    def inventory():
        d=load();sons=get_view('/api/biblioteca').get('sons',[]);projects=get_view('/api/projetos').get('projetos',[]);v=get_view('/api/vozes_criadas').get('vozes',{})
        items=[];images=dict(d['images'])
        tech=app.extensions.get('rms_incremental')
        cover_sha_by_url={x['url']:x['sha'] for x in tech.status().get('items',[]) } if tech else {}
        for x in sons:
            if not isinstance(x,dict) or not x.get('url'):continue
            k=key('b-',x['url']);item={**x,'candidate_id':k,'original_name':x.get('nome',''),'samples':[{'url':x['url'],'nome':x.get('nome',''),'duration':x.get('duration',x.get('duracao')),'waveform':x.get('waveform')}],'source_kind':'native_biblioteca'}
            u=x.get('capa') or x.get('cover')
            if img_url(u):
                image_id=key('i-',u);images.setdefault(image_id,{'id':image_id,'url':u,'name':pathlib.Path(u).name,'source':'capa existente'})
            items.append(item)
        for x in projects:
            if isinstance(x,dict) and 'id' in x:items.append({**x,'candidate_id':key('p-',x['id']),'original_name':x.get('nome',''),'tipo':'projeto','samples':[],'source_kind':'native_project'})
        if isinstance(v,dict):
            for name,params in v.items():items.append({'candidate_id':key('v-',name),'nome':name,'original_name':name,'tipo':'voz','tags':['Perfil de efeitos'],'samples':[],'source_kind':'native_voice_profile'})
        try:g=get_view('/api/treino/vozes').get('vozes',[])
        except Exception:g=[]
        for x in g:
            if isinstance(x,dict) and x.get('id'):
                items.append({'candidate_id':key('g-',x['id']),'nome':x.get('nome'),'original_name':x.get('nome'),'tipo':'voz','tags':['Amostras registradas'],'samples':x.get('audios',[]),'source_kind':'native_graph','confidence':x.get('confianca'),'validation':x.get('validacao')})
        from audio_banks_r32 import named_profiles
        items.extend(named_profiles(data))
        from vozes_r53 import itens_catalogo
        items.extend(itens_catalogo(data))
        for x in items:
            k=x['candidate_id'];x['nome']=d['aliases'].get(k,x.get('nome','Sem nome'));x['favorito']=d['favorites'].get(k,x.get('favorito',False))
            cover=d['covers'].get(k)
            if cover and cover['image_id'] in images:x['capa']=images[cover['image_id']]['url'];x['cover_transform']=cover;x['cover_origin']='manual'
            elif cover:x['cover_origin']='manual_unavailable'
            elif x.get('capa') or x.get('cover'):x.setdefault('cover_origin','existing')
            elif x.get('source_kind')=='native_biblioteca' and any(t in (x.get('tags') or []) for t in ('fonte_original','importado')):
                source_sha=(x.get('source_metadata') or {}).get('source_sha256') or cover_sha_by_url.get(x.get('url'))
                result=cover_store.lookup(x['url'],source_sha)
                x['cover_lookup_available']=True
                if result:
                    x['cover_state']=result['state']
                    if result['state']=='embedded':
                        x['capa']=result['cover_url'];x['cover_origin']='embedded';x['cover_metadata']=result['metadata']
        output_images=[{**v,'favorito':d['favorites'].get(k,False)} for k,v in images.items() if img_url(v.get('url'))]
        from biblioteca_r53 import filtrar_ocultos
        return filtrar_ocultos(data,items,output_images)
    @app.get('/api/r51/capas/status')
    def r51_cover_status():
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        return jsonify(schema='orfeu-embedded-cover/1',csrf=cover_token,supported=['id3_apic','id3_pic','mp4_covr','flac_picture','vorbis_picture','opus_picture','ffprobe_attached_pic'],metadata_only_list=True,manual_preserved=True,generated_cover=False)
    @app.post('/api/r51/capas/extrair')
    def r51_cover_extract():
        if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-COVER-CSRF')!=cover_token:return jsonify(error='origem/token'),403
        if request.content_length is None or request.content_length>4096:return jsonify(error='size'),413
        req=request.get_json(silent=True)
        if not isinstance(req,dict) or set(req)!={'id','confirmed'} or req.get('confirmed') is not True or not isinstance(req['id'],str):return jsonify(error='confirmação explícita requerida'),400
        with LOCK:
            items,_=inventory();x=next((v for v in items if v['candidate_id']==req['id']),None)
            if not x or x.get('source_kind')!='native_biblioteca' or not any(t in (x.get('tags') or []) for t in ('fonte_original','importado')):return jsonify(error='Original local não autorizado.'),404
            if load()['covers'].get(req['id']) or (x.get('cover_origin') not in (None,'embedded') and (x.get('capa') or x.get('cover'))):
                return jsonify(state='manual_preserved',reason='Capa existente mantida.',source_preserved=True)
            tech=app.extensions.get('rms_incremental')
            sha_meta=(x.get('source_metadata') or {}).get('source_sha256')
            if not sha_meta and tech:sha_meta=next((z['sha'] for z in tech.status().get('items',[]) if z['url']==x['url']),None)
            try:ff=tech.ff() if tech else None
            except (OSError,RuntimeError,ValueError):ff=None
            url=x['url']
        result=cover_store.extract(url,sha_meta,fallback=True,ffmpeg=ff)
        # A manual selection made concurrently still wins in inventory.
        with LOCK:
            if load()['covers'].get(req['id']):return jsonify(state='manual_preserved',reason='Capa manual mantida.',source_preserved=True)
        return jsonify(result)
    from audio_banks_r32 import register as register_banks
    register_banks(app,data,inventory)
    @app.get('/api/r5/catalogo')
    def r5_catalog(): 
        with LOCK:
            items,images=inventory();return jsonify(items=items,images=images,scope='candidate display overlay; no source mutation or training')
    workflow_db=data/'catalogo-resultados-r14.json'
    workflow_csrf=secrets.token_hex(32)
    def workflow_load():
        if not workflow_db.exists():return {}
        try:
            d=json.loads(workflow_db.read_text(encoding='utf8'))
            return d if isinstance(d,dict) else {}
        except (OSError,ValueError):return {}
    def product_stat(x):
        if x.get('source_kind')!='native_biblioteca':return None
        tags=x.get('tags') or []
        if 'fonte_original' in tags or 'importado' in tags:return None
        u=x.get('url')
        if not isinstance(u,str) or not re.fullmatch(r'/gerados/[^/\\?#]+\.(wav|mp3|flac|ogg|opus|m4a|aac|aiff?|wma|mp4|webm)',u,re.I):return None
        try:artifact=generated(data,pathlib.Path(u).name)
        except (OSError,ValueError):return None
        if not artifact.is_file():return None
        st=artifact.stat()
        if st.st_size<=0:return None
        return artifact,{'url':u,'bytes':st.st_size,'mtime_ns':st.st_mtime_ns}
    def artifact_sha(p):
        h=hashlib.sha256()
        with p.open('rb') as f:
            for raw in iter(lambda:f.read(1024*1024),b''):h.update(raw)
        return h.hexdigest()
    def workflow(items,images):
        receipts=workflow_load();inputs=[];archived=[];approved=[];pending=[];other=[]
        from audio_banks_r32 import profile_flags
        flags=profile_flags(data)
        pipeline=app.extensions.get('r15_pipeline');tech=app.extensions.get('rms_incremental')
        j=pipeline.status()['jobs'] if pipeline else {};by_url={x['url']:x['sha'] for x in tech.status()['items']} if tech else {}
        for x in items:
            if x.get('source_kind')=='native_biblioteca' and ('fonte_original' in (x.get('tags') or []) or 'importado' in (x.get('tags') or [])):
                job=j.get(by_url.get(x['url']),{})
                row={**x,'workflow_stage':'input','product_status':'not_produced'}
                if job.get('state')=='archived':archived.append({**row,'workflow_stage':'archived','mining_receipt_sha256':job.get('receipt_sha256')})
                else:inputs.append(row)
                continue
            st=product_stat(x)
            if st is None:other.append(x);continue
            r=receipts.get(x['candidate_id'])
            if flags.get(x['candidate_id']) in ('rejected','awaiting_reference_validation'):
                pending.append({**x,'product_status':'awaiting_validation','artifact_exists':True,'profile_feedback':flags[x['candidate_id']]});continue
            if isinstance(r,dict) and r.get('status')=='approved' and r.get('stat')==st[1] and re.fullmatch('[0-9a-f]{64}',str(r.get('sha256',''))):
                approved.append({**x,'product_status':'approved','approval_receipt':r['sha256']})
            else:pending.append({**x,'product_status':'awaiting_validation','artifact_exists':True})
        return {'inputs':inputs,'archived_inputs':archived,'approved':approved,'awaiting_validation':pending,'other_workspaces':other,'images':images,
                'counts':{'inputs':len(inputs),'archived':len(archived),'approved':len(approved),'awaiting_validation':len(pending),'other_workspaces':len(other)},'csrf':workflow_csrf,'cover_csrf':cover_token}
    def approve_products(products):
        if not isinstance(products,list) or not products:raise ValueError('Sem artefatos')
        with LOCK:
            items,_=inventory();receipts=workflow_load()
            for p in products:
                x=next((x for x in items if x.get('url')==p['url'] and any(t in (x.get('tags') or []) for t in ('r15','r27-voice-reference'))),None)
                st=product_stat(x) if x else None
                if not st or artifact_sha(st[0])!=p['sha256'] or product_stat(x)[1]!=st[1]:raise ValueError('Artefato não verificável')
                receipts[x['candidate_id']]={'status':'approved','stat':st[1],'sha256':p['sha256'],'approved_utc':time.time(),'confirmed_by_user':True}
            tmp=workflow_db.with_suffix('.tmp');tmp.write_text(json.dumps(receipts,ensure_ascii=False),encoding='utf8');os.replace(tmp,workflow_db)
    app.extensions['r14_approve_products']=approve_products
    @app.get('/api/r5/catalogo/fluxo')
    def r5_workflow():
        with LOCK:
            items,images=inventory();return jsonify(workflow(items,images))
    @app.post('/api/r5/catalogo/validar-resultado')
    def r5_approve_result():
        if not origin_ok() or request.headers.get('X-ORFEU-RESULT-CSRF')!=workflow_csrf:return jsonify(error='origem/token'),403
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or set(d)!={'id','confirmed'} or d['confirmed'] is not True:return jsonify(error='confirmação explícita requerida'),400
        with LOCK:
            items,images=inventory();x=next((i for i in items if i['candidate_id']==d['id']),None)
            candidate=product_stat(x) if x else None
            if not candidate:return jsonify(error='Resultado produzido local não comprovado; original não é produto.'),422
            p,st=candidate;dig=artifact_sha(p)
            current=product_stat(x)
            if not current or current[1]!=st:return jsonify(error='Arquivo mudou durante validação'),409
            receipts=workflow_load();receipts[x['candidate_id']]={'status':'approved','stat':st,'sha256':dig,'approved_utc':time.time(),'confirmed_by_user':True}
            tmp=workflow_db.with_suffix('.tmp');tmp.write_text(json.dumps(receipts,ensure_ascii=False),encoding='utf8');os.replace(tmp,workflow_db)
            return jsonify(saved=True,product_status='approved',artifact_sha256=dig)
    def origin_ok():return request.headers.get('Origin') in (None,request.host_url.rstrip('/'))
    @app.post('/api/r5/catalogo/editar')
    def r5_edit():
        if not origin_ok():return jsonify(error='origin'),403
        if request.content_length is None or request.content_length>8192:return jsonify(error='size'),413
        x=request.get_json(silent=True)
        if not isinstance(x,dict) or set(x)!={'id','kind','value'}:return jsonify(error='schema'),400
        with LOCK:
            items,images=inventory();ids={i['candidate_id'] for i in items};imageids={i['id'] for i in images};d=load()
            if x['kind']=='alias':
                if x['id'] not in ids or not isinstance(x['value'],str) or not 1<=len(x['value'].strip())<=120:return jsonify(error='alias'),400
                d['aliases'][x['id']]=x['value'].strip()
            elif x['kind']=='favorite':
                if x['id'] not in ids|imageids or type(x['value']) is not bool:return jsonify(error='favorite'),400
                d['favorites'][x['id']]=x['value']
            else:return jsonify(error='kind'),400
            save(d);return jsonify(saved=True,source_changed=False)
    @app.post('/api/r5/catalogo/capa')
    def r5_cover():
        if not origin_ok():return jsonify(error='origin'),403
        if request.content_length is None or request.content_length>8192:return jsonify(error='size'),413
        x=request.get_json(silent=True)
        if not isinstance(x,dict) or set(x)!={'item_id','image_id','zoom','rotation','x','y'}:return jsonify(error='schema'),400
        if type(x['rotation']) is not int or x['rotation'] not in (0,90,180,270):return jsonify(error='rotation'),400
        for key_,lo,hi in [('zoom',1,3),('x',0,100),('y',0,100)]:
            v=x[key_]
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:return jsonify(error='geometry'),400
        with LOCK:
            items,images=inventory()
            if x['item_id'] not in {i['candidate_id'] for i in items} or x['image_id'] not in {i['id'] for i in images}:return jsonify(error='reference'),404
            d=load();d['covers'][x['item_id']]={k:x[k] for k in ('image_id','zoom','rotation','x','y')};save(d)
        return jsonify(saved=True,source_changed=False,scope='cover display transform in isolated candidate')
    @app.post('/api/r5/catalogo/imagem')
    def r5_image():
        if not origin_ok():return jsonify(error='origin'),403
        if request.content_length is None or request.content_length>21*1024*1024:return jsonify(error='size'),413
        f=request.files.get('image')
        if not f:return jsonify(error='image'),400
        raw=f.stream.read(20*1024*1024+1)
        if len(raw)>20*1024*1024:return jsonify(error='size'),413
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>30_000_000:raise ValueError()
                fmt={'PNG':'png','JPEG':'jpg','WEBP':'webp'}[im.format];im.verify()
        except Exception:return jsonify(error='invalid image'),400
        digest=hashlib.sha256(raw).hexdigest();ident=key('i-',digest);name='r5-img-'+digest+'.'+fmt;p=output/name
        with LOCK:
            for existing in inventory()[1]:
                q=output/pathlib.Path(existing['url']).name
                if q.is_file() and hashlib.sha256(q.read_bytes()).hexdigest()==digest:return jsonify(saved=True,id=existing['id'],url=existing['url'],sha256=digest,source_changed=False,deduplicated=True)
            if not p.exists():
                tmp=p.with_suffix('.tmp');tmp.write_bytes(raw);os.replace(tmp,p)
            elif hashlib.sha256(p.read_bytes()).hexdigest()!=digest:return jsonify(error='hash conflict'),409
            d=load();d['images'].setdefault(ident,{'id':ident,'url':'/gerados/'+name,'name':pathlib.Path(f.filename or name).name[:120],'source':'importação autorizada pelo operador, bytes preservados'});save(d)
        return jsonify(saved=True,id=ident,url='/gerados/'+name,sha256=digest,source_changed=False)