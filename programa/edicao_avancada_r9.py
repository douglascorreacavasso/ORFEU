
"""ORFEU optional non-generative editing envelopes and stereo XYZ spatial pan."""
from pathlib import Path
import math, hashlib, json, os, threading, tempfile, uuid
import numpy as np
import soundfile as sf
import efeitos_arranjo as legacy_fx
import arranjo as legacy_arranjo
SR=48000
MAX_FRAMES=SR*60  # bounded first optional renderer, not the legacy max
MAX_POINTS=256
MAX_OBJECTS=4
BLOCK=65536
LOCK=threading.Lock()
AUT_SCHEMA='orfeu-automation-envelope/1'
SPACE_SCHEMA='orfeu-stereo-spatial-scene/1'
AUT_LIMITS={'ganho_db':(-60.,12.),'balanco':(-1.,1.),'delay_mix':(0.,1.),'reverb_mix':(0.,1.),'limiter_ceiling_db':(-12.,0.)}
COORD_MAX=100.
def _real(v,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Parametro numerico invalido ou fora do limite.')
    return float(v)
def _int(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError('Indice de amostra invalido.')
    return v
def _exact(d,keys):
    if not isinstance(d,dict) or set(d)!=set(keys):raise ValueError('Contrato ou campos invalidos.')
def _header(d,schema,keys):
    if d is None:return {'schema':schema,'enabled':False}
    if not isinstance(d,dict) or d.get('schema')!=schema or type(d.get('enabled')) is not bool:raise ValueError('Schema/opt-in invalido.')
    if not d['enabled']:
        _exact(d,('schema','enabled'));return dict(d)
    _exact(d,keys)
    if d['sample_rate']!=SR or type(d['sample_rate']) is not int:raise ValueError('Apenas PCM 48 kHz neste motor; sem resampling implicito.')
    _int(d['frames'],960,MAX_FRAMES)
    return d
def _points(raw,frames,limits,fields):
    _exact(raw,('interpolation','points'))
    if raw['interpolation'] not in ('linear','smoothstep'):raise ValueError('Curva nao suportada.')
    points=raw['points']
    if not isinstance(points,list) or not 1<=len(points)<=MAX_POINTS:raise ValueError('Curva requer 1 a 256 keyframes.')
    out=[];last=-1
    for p in points:
        _exact(p,('frame',*fields));frame=_int(p['frame'],0,frames-1)
        if frame<=last or (last>=0 and frame-last<48):raise ValueError('Keyframes crescentes e unicos; distancia minima 1 ms.')
        out.append({'frame':frame,**{k:_real(p[k],*limits[k]) for k in fields}});last=frame
    return {'interpolation':raw['interpolation'],'points':out}
def _effect(name,raw):
    if name not in ('delay','reverb','limiter'):raise ValueError('Efeito nao automatizavel neste contrato.')
    fields={'delay':('ms','feedback','mix'),'reverb':('room','mix'),'limiter':('ceiling_db',)}[name]
    _exact(raw,fields)
    vals=legacy_fx.validar_cadeia([{'tipo':name,'params':raw,'ativo':True}],set())[0]['params']
    return {k:float(vals[k]) for k in fields}
def validar_automacao(d):
    d=_header(d,AUT_SCHEMA,('schema','enabled','sample_rate','frames','static','curves','effects'))
    if not d['enabled']:return d
    _exact(d['static'],('ganho_db','balanco'))
    static={k:_real(d['static'][k],*AUT_LIMITS[k]) for k in ('ganho_db','balanco')}
    if not isinstance(d['effects'],dict) or len(d['effects'])>3:raise ValueError('Efeitos invalidos.')
    effects={k:_effect(k,v) for k,v in d['effects'].items()}
    if not isinstance(d['curves'],dict) or any(k not in AUT_LIMITS for k in d['curves']):raise ValueError('Parametro sem suporte.')
    requires={'delay_mix':'delay','reverb_mix':'reverb','limiter_ceiling_db':'limiter'}
    curves={}
    for k,v in d['curves'].items():
        if k in requires and requires[k] not in effects:raise ValueError('Curva de efeito requer efeito declarado.')
        curves[k]=_points(v,d['frames'],{'value':AUT_LIMITS[k]},('value',))
    return {'schema':AUT_SCHEMA,'enabled':True,'sample_rate':SR,'frames':d['frames'],'static':static,'curves':curves,'effects':effects}
def _curve(curve,positions,key='value'):
    points=curve['points'];xp=np.asarray([p['frame'] for p in points],dtype=np.int64);yp=np.asarray([p[key] for p in points],dtype=np.float64)
    if len(xp)==1:return np.full(positions.shape,yp[0],dtype=np.float64)
    if curve['interpolation']=='linear':return np.interp(positions,xp,yp)
    # Bounded cubic smoothstep: sample-exact endpoints, constant extrapolation, C1 at keyframes.
    i=np.clip(np.searchsorted(xp,positions,side='right')-1,0,len(xp)-2)
    u=np.clip((positions-xp[i])/(xp[i+1]-xp[i]),0.,1.)
    return yp[i]+(yp[i+1]-yp[i])*(u*u*(3.-2.*u))
def amostrar_envelope(curve,frames,field='value'):
    _int(frames,960,MAX_FRAMES);return _curve(curve,np.arange(frames,dtype=np.int64),field)
def quadro_ms(ms):
    return _int(ms,0,MAX_FRAMES//48)*48
def _signal(samples,sr,frames=None,mono=False):
    if type(sr) is not int or sr!=SR:raise ValueError('Taxa 48 kHz exigida.')
    a=np.asarray(samples)
    if a.dtype.kind not in ('f','i','u') or a.ndim not in (1,2):raise ValueError('PCM numerico invalido.')
    if frames is not None and len(a)!=frames:raise ValueError('Comprimento de PCM diverge do contrato.')
    _int(len(a),960,MAX_FRAMES)
    if a.ndim==2 and a.shape[1] not in ((1,) if mono else (1,2)):raise ValueError('Canal invalido; espacial exige fonte mono sem downmix.')
    if not np.isfinite(a).all() or float(np.max(np.abs(a)))>16:raise ValueError('PCM nao finito ou amplitude invalida.')
    return np.array(a,dtype=np.float32,copy=True)
def _value(config,param,positions):
    if param in config['curves']:return _curve(config['curves'][param],positions)
    if param in config['static']:return config['static'][param]
    if param=='delay_mix':return config['effects']['delay']['mix']
    if param=='reverb_mix':return config['effects']['reverb']['mix']
    if param=='limiter_ceiling_db':return config['effects']['limiter']['ceiling_db']
    raise ValueError('Parametro invalido.')
def _meta(y):
    peak=float(np.max(np.abs(y)))
    return {'frames':len(y),'sample_rate':SR,'channels':1 if y.ndim==1 else y.shape[1],
            'sample_peak':peak,'peak_above_0dbfs':peak>1.,'generative':False,'trained':False,'microphone':False}
def _check(cb):
    if cb is not None:cb()
def aplicar_automacao(samples,sr,config,guard=None):
    c=validar_automacao(config);x=_signal(samples,sr,c.get('frames'))
    _check(guard)
    if not c['enabled']:
        original=np.array(samples,copy=True);return original,{**_meta(original),'enabled':False,'legacy_untouched':True}
    if x.ndim==1:x=x[:,None]
    if x.shape[1]==1:x=np.repeat(x,2,axis=1)
    # Reuse the *native* delay/reverb with constant physical params, automate wet/dry only.
    # Explicit order: delay -> reverb -> legacy-style gain/balance -> sample ceiling.
    for kind in ('delay','reverb'):
        if kind not in c['effects']:continue
        target=kind+'_mix';settings=c['effects'][kind]
        if target not in c['curves'] and settings['mix']==0:continue
        _check(guard)
        dry=x.copy();wet=x.copy()
        fx=legacy_fx.validar_cadeia([{'tipo':kind,'params':{**settings,'mix':1.},'ativo':True}],set())
        legacy_fx.cadeia(wet,fx)
        _check(guard)
        for start in range(0,len(x),BLOCK):
            stop=min(len(x),start+BLOCK);t=np.arange(start,stop,dtype=np.int64);m=np.broadcast_to(_value(c,target,t),(len(t),))[:,None]
            x[start:stop]=(1-m)*dry[start:stop]+m*wet[start:stop]
        del dry,wet
    for start in range(0,len(x),BLOCK):
        stop=min(len(x),start+BLOCK);t=np.arange(start,stop,dtype=np.int64);b=x[start:stop]
        g=10**(np.asarray(_value(c,'ganho_db',t))/20);p=_value(c,'balanco',t)
        b[:,0]*=g*np.minimum(1,1-p);b[:,1]*=g*np.minimum(1,1+p)
        if 'limiter' in c['effects']:
            lim=10**(np.asarray(_value(c,'limiter_ceiling_db',t))/20)
            b*=np.minimum(1.,lim/np.maximum(np.max(np.abs(b),axis=1),1e-12))[:,None]
        if start%(BLOCK*8)==0:_check(guard)
    if not np.isfinite(x).all():raise RuntimeError('Saida DSP nao finita.')
    _check(guard)
    return x,{**_meta(x),'enabled':True,'curves':sorted(c['curves']),'effects':sorted(c['effects']),
              'effect_order':['delay','reverb','ganho_db','balanco','limiter'],'legacy_dsp_mix_reused':True}
def validar_espaco(d):
    d=_header(d,SPACE_SCHEMA,('schema','enabled','sample_rate','frames','ceiling_db','objects'))
    if not d['enabled']:return d
    ceiling=_real(d['ceiling_db'],-30.,0.)
    if not isinstance(d['objects'],list) or not 1<=len(d['objects'])<=MAX_OBJECTS:raise ValueError('Cena exige 1-4 objetos.')
    objects=[];ids=set();fields=('x','y','z');limits={k:(-COORD_MAX,COORD_MAX) for k in fields}
    for obj in d['objects']:
        _exact(obj,('id','ganho_db','trajectory'));ident=legacy_arranjo.ident(obj['id'])
        if ident in ids:raise ValueError('ID duplicado.')
        ids.add(ident)
        objects.append({'id':ident,'ganho_db':_real(obj['ganho_db'],-60.,0.),'trajectory':_points(obj['trajectory'],d['frames'],limits,fields)})
    return {'schema':SPACE_SCHEMA,'enabled':True,'sample_rate':SR,'frames':d['frames'],'ceiling_db':ceiling,'objects':objects}
def _position(traj,t):
    xyz=np.column_stack([_curve(traj,t,k) for k in ('x','y','z')])
    distance=np.linalg.norm(xyz,axis=1)
    denom=np.maximum(1.,distance) # 1 m reference AND smooth pan through listener origin
    attenuation=1./denom
    pan=np.clip(xyz[:,0]/denom,-1.,1.)
    theta=(pan+1)*np.pi/4
    return np.column_stack((np.cos(theta),np.sin(theta)))*attenuation[:,None]
def renderizar_espaco(sources,sr,config,guard=None):
    c=validar_espaco(config)
    if not c['enabled']:raise ValueError('Espaco opcional desativado; use caminho legado sem alteracao.')
    if not isinstance(sources,dict) or set(sources)!={o['id'] for o in c['objects']}:raise ValueError('Fontes nao correspondem aos objetos.')
    _check(guard);mix=np.zeros((c['frames'],2),dtype=np.float32)
    for obj in c['objects']:
        src=_signal(sources[obj['id']],sr,c['frames'],mono=True).reshape(-1)
        scale=10**(obj['ganho_db']/20)
        for start in range(0,c['frames'],BLOCK):
            stop=min(c['frames'],start+BLOCK);t=np.arange(start,stop,dtype=np.int64)
            mix[start:stop]+=src[start:stop,None]*scale*_position(obj['trajectory'],t)
            if start%(BLOCK*8)==0:_check(guard)
    if not np.isfinite(mix).all():raise RuntimeError('Saida DSP nao finita.')
    before=float(np.max(np.abs(mix)));factor=min(1.,10**(c['ceiling_db']/20)/max(before,1e-12));mix*=factor
    _check(guard)
    return mix,{**_meta(mix),'enabled':True,'objects':len(c['objects']),'mode':'stereo_xyz_pan_attenuation','distance_reference_m':1.,
                'pan_law':'equal_power','ceiling_global_attenuation':factor,'hrtf':False,'binaural':False,'full_3d_acoustics':False,
                'elevation_localization':False,'front_back_localization':False,'gesture_inferred':False}
def resource_guard():
    try:
        import psutil
        if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.15)>=65:raise RuntimeError('Recursos em uso; render opcional pausado antes de gravar.')
    except ImportError as e:raise RuntimeError('Guard de recursos indisponivel; execute pelo ambiente homologado.') from e
def _h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def _canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def _inspect_source(out,url):
    p=legacy_arranjo.source_path(out,url)
    if p.suffix.lower() not in ('.wav','.flac'):raise ValueError('PCM local WAV/FLAC; converta explicitamente antes.')
    rel=url[len('/gerados/'):]
    for part in (out/rel).parents:
        if part==out:break
        if part.is_symlink() or (hasattr(part,'is_junction') and part.is_junction()):raise ValueError('Link/reparse em fonte.')
    raw=out/rel
    if raw.is_symlink() or (hasattr(raw,'is_junction') and raw.is_junction()):raise ValueError('Link em fonte.')
    if not p.resolve().is_relative_to(out) or not p.is_file():raise ValueError('Fonte ausente.')
    native=legacy_arranjo.fonte(out,url);info=sf.info(p)
    if info.samplerate!=SR or not 960<=info.frames<=MAX_FRAMES or info.channels not in (1,2):raise ValueError('PCM local 48 kHz, 20 ms a 60 s, mono ou estereo exigido.')
    digest=_h(p)
    if legacy_arranjo.stamp(p)!=native['identidade']:raise ValueError('Fonte alterada durante identificacao.')
    return p,{'url':url,'identity':native['identidade'],'sha256':digest,'sample_rate':int(info.samplerate),'frames':int(info.frames),'channels':int(info.channels),'duration_s':info.frames/SR}
def _safe_source(out,s,frames,mono=False):
    _exact(s,('url','identity','sha256'))
    if not isinstance(s['sha256'],str) or len(s['sha256'])!=64 or any(c not in '0123456789abcdef' for c in s['sha256']):raise ValueError('SHA fonte invalido.')
    p,meta=_inspect_source(out,s['url'])
    if s['identity']!=meta['identity'] or s['sha256']!=meta['sha256']:raise ValueError('Fonte mudou; reimporte explicitamente.')
    if meta['frames']!=frames or meta['channels'] not in ((1,) if mono else (1,2)):raise ValueError('PCM nao corresponde ao contrato de amostras/canais.')
    a,sr=sf.read(p,dtype='float32',always_2d=True)
    if sr!=SR:raise ValueError('Taxa invalida.')
    return a,p,{'source_sha256':s['sha256'],'identity':s['identity']}
def capabilities(enabled=False):
    return {'schema':'orfeu-edicao-avancada-capabilities/1','enabled':bool(enabled),'automation':{'schema':AUT_SCHEMA,'params':AUT_LIMITS,'curves':['linear','smoothstep'],'max_points':MAX_POINTS,'minimum_keyframe_spacing_frames':48,'effect_params':'fixed delay ms/feedback and reverb room; only their wet mix and limiter sample ceiling automated; no other FX automation'},
            'spatial':{'schema':SPACE_SCHEMA,'mode':'stereo_xyz_pan_attenuation','max_objects':MAX_OBJECTS,'coordinates':'x right, y up, z forward; relative listener origin; stereo pan only; distance attenuation from 1 m','hrtf':False,'binaural':False,'gesture_inferred':False,'front_back_localization':False,'elevation_localization':False},
            'sample_rate':SR,'max_frames':MAX_FRAMES,'max_seconds':MAX_FRAMES/SR,'source_formats':['wav','flac'],'microphone':False,'generative':False,'training':False,'legacy_routes_unchanged':True}
def registrar(app,out_dir,enabled=False,legacy_locks=()):
    from flask import request,jsonify
    if type(enabled) is not bool:raise ValueError('Opt-in booleano exigido.')
    out=Path(out_dir).resolve()
    def payload():
        if request.content_length is None or request.content_length>200000:raise ValueError('Tamanho do pedido excedido.')
        d=request.get_json(silent=True)
        if not isinstance(d,dict):raise ValueError('Pedido invalido.')
        return d
    @app.get('/api/edicao-avancada/capacidades')
    def ed_cap():return jsonify(capabilities(enabled))
    @app.post('/api/edicao-avancada/fonte')
    def ed_source():
        if not enabled:return jsonify(erro='Motor opcional desativado; legado preservado.'),403
        try:
            d=payload();_exact(d,('url','confirmed'))
            if d['confirmed'] is not True:raise ValueError('Confirme a identificacao da fonte local.')
            resource_guard();_,meta=_inspect_source(out,d['url'])
            return jsonify(source={k:meta[k] for k in ('url','identity','sha256')},sample_rate=meta['sample_rate'],frames=meta['frames'],channels=meta['channels'],duration_s=meta['duration_s'],no_audio_output=True)
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),422
        except (OSError,RuntimeError) as e:return jsonify(erro='Identificacao local indisponivel.',detail=type(e).__name__),409
    @app.post('/api/edicao-avancada/validar')
    def ed_validate():
        if not enabled:return jsonify(erro='Motor opcional desativado; legado preservado.'),403
        try:
            p=payload();_exact(p,('mode','configuration'))
            if p['mode'] not in ('automation','spatial'):raise ValueError('Modo invalido.')
            c=(validar_automacao if p['mode']=='automation' else validar_espaco)(p['configuration'])
            return jsonify(configuration=c,validated=True,no_audio_output=True)
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),422
    @app.post('/api/edicao-avancada/render')
    def ed_render():
        if not enabled:return jsonify(erro='Motor opcional desativado; legado preservado.'),403
        locks=[]
        try:
            for lock in (LOCK,*legacy_locks):
                if not lock.acquire(blocking=False):return jsonify(erro='Render existente em andamento; aguarde.'),409
                locks.append(lock)
            p=payload();_exact(p,('mode','configuration','sources','confirmed'))
            if p['confirmed'] is not True:raise ValueError('Confirme a edicao nao generativa da fonte local.')
            if p['mode'] not in ('automation','spatial'):raise ValueError('Modo invalido.')
            resource_guard()
            if p['mode']=='automation':
                c=validar_automacao(p['configuration'])
                if not c['enabled']:raise ValueError('Opcional desativado; sem render.')
                _exact(p['sources'],('track',))
                a,src,ref=_safe_source(out,p['sources']['track'],c['frames']);checks=[(src,ref)]
                y,meta=aplicar_automacao(a,SR,c,resource_guard)
            else:
                c=validar_espaco(p['configuration'])
                if not c['enabled']:raise ValueError('Opcional desativado; sem render.')
                _exact(p['sources'],tuple(o['id'] for o in c['objects']))
                sources={};checks=[]
                for o in c['objects']:
                    a,src,ref=_safe_source(out,p['sources'][o['id']],c['frames'],mono=True);sources[o['id']]=a;checks.append((src,ref))
                y,meta=renderizar_espaco(sources,SR,c,resource_guard)
            for src,ref in checks:
                if _h(src)!=ref['source_sha256'] or legacy_arranjo.stamp(src)!=ref['identity']:raise ValueError('Fonte alterada durante edicao.')
            resource_guard()
            folder=out/'edicao_avancada'
            if folder.exists() and (folder.is_symlink() or (hasattr(folder,'is_junction') and folder.is_junction())):raise ValueError('Destino invalido.')
            folder.mkdir(exist_ok=True)
            if not folder.resolve().is_relative_to(out):raise ValueError('Destino fora do acervo.')
            name='edicao_'+uuid.uuid4().hex
            destdir=folder/name
            with tempfile.TemporaryDirectory(dir=folder,prefix='.edicao-') as temp:
                stage=Path(temp);tmp=stage/'resultado.wav';sf.write(tmp,y,SR,subtype='FLOAT')
                info=sf.info(tmp);assert info.frames==len(y) and info.channels==2 and info.samplerate==SR
                if destdir.exists():raise RuntimeError('Destino existente.')
                receipt={'schema':'orfeu-edicao-avancada-receipt/1','mode':p['mode'],'configuration_sha256':hashlib.sha256(_canon(c)).hexdigest(),'sources':[ref for _,ref in checks],'output_sha256':_h(tmp),'output_url':'/gerados/edicao_avancada/'+name+'/resultado.wav','receipt_url':'/gerados/edicao_avancada/'+name+'/recibo.json','source_preserved':True,**meta}
                receipt['receipt_sha256']=hashlib.sha256(_canon(receipt)).hexdigest()
                rtmp=stage/'recibo.json'
                with rtmp.open('x',encoding='utf8') as f:json.dump(receipt,f,indent=2);f.flush();os.fsync(f.fileno())
                for source,ref in checks:
                    if _h(source)!=ref['source_sha256'] or legacy_arranjo.stamp(source)!=ref['identity']:raise ValueError('Fonte alterada durante edicao.')
                resource_guard()
                os.rename(stage,destdir) # new UUID directory; atomic pair publication
            return jsonify(receipt)
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),422
        except (OSError,RuntimeError) as e:return jsonify(erro='Render opcional indisponivel; fontes preservadas, sem fallback silencioso.',detail=type(e).__name__),409
        finally:
            for lock in reversed(locks):lock.release()

