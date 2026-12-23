"""ORFEU redesign: bounded fixture-only laboratory; never opens user profiles."""
import hashlib
import os
if __name__ == "__main__":
    os.environ.pop("ORFEU_DATA_DIR", None)
from pathlib import Path
import re
import secrets
import shutil
import subprocess
from threading import RLock
from tempfile import TemporaryDirectory
import wave

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
from werkzeug.serving import make_server
import numpy as np
import soundfile as sf

import midi_studio as midi
import mix_profissional as mix
import loops_studio as loops
import smr_studio as smr
import qualidade_sonora as quality
from qualidade_diagnostico import curva
from edicao_musica import aplicar
from sessao_local import Sessions
from persistencia_galeria import salvar_json
from redesign_queue import LocalQueue
from redesign_extras import projects,similar,video
import redesign_timbre as timbre
import redesign_calibration as calibration

WEB = Path(__file__).with_name('web')
TITLE = 'Exemplo autoral: quatro notas'

def render(project):
    a, meta = midi.sintetizar(project)
    return a * .4, meta['taxa_hz']

def sequence(seed,bpm,roots=(60,64,67,72)):
    import random
    r=random.Random(seed)
    return midi.validar({'tempo':round(60_000_000/bpm),'compasso':[4,4],'notas':[
        {'inicio':i*480,'duracao':400,'nota':n,'velocidade':r.randint(65,92)} for i,n in enumerate(roots)]})

def audio_info(p):
    a,s=sf.read(p,always_2d=True,dtype='float32')
    with wave.open(str(p),'rb') as w:
        pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype('int32')
    return {'taxa_hz':s,'canais':a.shape[1],'frames':a.shape[0],'rms':float(np.sqrt(np.mean(a*a))),
            'dc_por_canal':[float(x) for x in np.mean(a,axis=0)],'amostras_no_trilho':int(np.count_nonzero((pcm==-32768)|(pcm==32767))),
            'pico_amostral':float(np.max(np.abs(a)))}

def app_for(root,ff,calibration_profile=None):
    ref=calibration.load(calibration_profile) if calibration_profile else None
    root=Path(root); root.mkdir(exist_ok=True)
    app=Flask(__name__,static_folder=None)
    app.config['MAX_CONTENT_LENGTH']=4096
    sessions=Sessions(root/'sessoes')
    projects_db=projects(root)
    token=secrets.token_urlsafe(32)
    worker_token=secrets.token_urlsafe(32)
    catalog={}
    retired={}
    associations=[]
    graph=[]
    artifacts_lock=RLock()
    reports={'FFmpeg':{'versao':None,'flite':False,'licenca_build':'não verificada'}}
    license_path=Path('/usr/share/doc/libflite1/copyright')
    if ff:
        about=subprocess.run([ff,'-version'],capture_output=True,text=True,timeout=6,check=True).stdout
        filt=subprocess.run([ff,'-hide_banner','-filters'],capture_output=True,text=True,timeout=6,check=True).stdout
        has_lic=license_path.is_file() and 'All other files are under following license' in license_path.read_text(errors='replace')
        reports['FFmpeg']={'versao':about.splitlines()[0].split(' Copyright')[0], 'flite':bool(re.search(r'\bflite\b',filt)) and has_lic,
                           'licenca_build':'build declara --enable-gpl' if '--enable-gpl' in about else 'não verificada',
                           'flite_licenca':'CMU permissiva conforme copyright local do pacote' if has_lic else None,
                           'flite_idioma':'en-US (kal)', 'redistribui_binarios':False}
    recipes=[]
    initial=root/'demo.wav'; sf.write(initial,*render(sequence(5,106)),subtype='PCM_16')
    catalog['demo']={'nome':TITLE,'origem':'fixture_sintetica','formato':'wav'}
    def alloc(kind,fmt):
        key=kind+'-'+secrets.token_hex(5)
        return key,root/(key+'.'+fmt)
    def keep(key,path,name):
        with artifacts_lock:catalog[key]={'nome':name,'origem':'gerado_na_sessao_temporaria','formato':path.suffix[1:]}
        return {'id':key,'arquivo':'/laboratorio/arquivo/'+key,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    def event(kind,details):
        graph.append({'acao':kind,'ordem':len(graph)+1,'resultado':details,'fonte':'fixture autoral'})
    def write_wav(kind,a,s):
        key,p=alloc(kind,'wav'); sf.write(p,a,s,subtype='PCM_16')
        return keep(key,p,kind)
    @app.before_request
    def local_only():
        if not re.fullmatch(r'127\.0\.0\.1:\d+',request.host):abort(403)
        if request.method=='POST':
            auth=request.headers.get('X-Orfeu-Laboratorio','')
            valid=request.headers.get('Origin','')=='http://'+request.host and secrets.compare_digest(auth.encode('utf8'),token.encode('ascii'))
            if not valid:abort(403)
            if not request.is_json:abort(415)
    @app.after_request
    def local_headers(res):
        res.headers['Cache-Control']='no-store'
        res.headers['X-Content-Type-Options']='nosniff'
        res.headers['Referrer-Policy']='no-referrer'
        return res
    @app.get('/')
    def launch():
        return send_from_directory(WEB/'redesign','index.html')
    @app.get('/redesign/<path:name>')
    def candidate(name):
        if name not in ('index.html','studio.js','style.css','functional.js','logo.svg'):abort(404)
        return send_from_directory(WEB/'redesign',name)
    @app.get('/<path:name>')
    def web(name):
        if name in ('studio.js','style.css','functional.js','logo.svg'):
            return candidate(name)
        return send_from_directory(WEB,name)
    @app.get('/laboratorio/status')
    def status():
        return jsonify(token=token,modo='perfil_temporario',ffmpeg=bool(ff),neural=False,modelos_neurais_carregados=0,mlp_cpu_sintetico_sob_demanda=True,motores=reports)
    @app.get('/laboratorio/calibracao')
    def cohort_calibration():
        return jsonify(ref if ref else {'available':False,'auto_apply':False})
    @app.get('/laboratorio/onda')
    def waveform():
        a,rate=sf.read(initial,dtype='float32')
        return jsonify(duracao_s=len(a)/rate,amplitude=[round(float(np.max(np.abs(chunk))),5) for chunk in np.array_split(a,120)],origem='fixture_sintetica')
    @app.get('/laboratorio/biblioteca')
    def library():
        with artifacts_lock:return jsonify(itens=[dict(id=k,**v) for k,v in catalog.items()])
    @app.get('/laboratorio/arquivo/<key>')
    def artifact(key):
        with artifacts_lock:
            if key not in catalog:abort(404)
            return send_file(root/(key+'.'+catalog[key]['formato']),as_attachment=True)
    @app.post('/laboratorio/<mesa>')
    def execute(mesa):
        if request.headers.get('X-Orfeu-Worker') != worker_token:abort(403)
        d=request.get_json(silent=True)
        try:
            if type(d) is not dict or len(graph)>=40:raise ValueError()
            layouts={'timbre':{'seed','bpm','classe'},'triagem':set(),'musica':{'seed','bpm'},'daw':{'ganhos','panoramas','automacao'},
                     'qualidade':{'perfil'},'dj':{'crossfade'},'beatbox':{'bpm','seed','passos'},'pads':{'bpm','seed','grade'},'extensao':{'segundos','modo'},'tts':{'frase'},'projetos':{'acao','nome','pid','arquivo'},'dna':{'fonte'},'video':set(),
                     'asmr':{'seed'},'edicao':{'operacao','ini','fim'},'restaurar':{'take'},'palavras':{'rotulo'},'orquestrador':set()}
            if mesa not in layouts:abort(404)
            if set(d)!=layouts[mesa]:raise ValueError()
            def bounded(v,lo,hi,cls=(int,float)):
                if type(v) not in cls or not lo<=v<=hi:raise ValueError()
                return v
            res={}
            if mesa=='triagem':
                res={'mesura':audio_info(initial),'origem':'tom sintético, não é voz','clonagem':'indisponível'}
            if mesa=='timbre':
                seed=bounded(d['seed'],0,999999,(int,)); bpm=bounded(d['bpm'],70,170,(int,))
                if d['classe'] not in timbre.LABELS:raise ValueError()
                a,s,rec=timbre.run(seed,bpm,d['classe'])
                res={**write_wav('timbre',a,s),**rec,'pcm':{'frames':len(a),'taxa_hz':s,'pico_amostral':float(np.max(np.abs(a)))}}
            if mesa=='musica':
                seed=bounded(d['seed'],0,999999,(int,)); bpm=bounded(d['bpm'],70,170,(int,))
                p=sequence(seed,bpm)
                key,out=alloc('receita','mid');out.write_bytes(midi.exportar(p))
                res=keep(key,out,'MIDI · receita '+str(seed))
                entry={'seed':seed,'bpm':bpm,'projeto':p,'id':key}
                old=sessions.read('midi'); doc=sessions.write('midi',old['revisao'],entry)
                recipes.append({'id':key,'seed':seed,'bpm':bpm,'revisao':doc['revisao']})
                res.update(receita=entry,takes=recipes[:])
            if mesa=='restaurar':
                i=bounded(d['take'],1,len(recipes),(int,))
                target=recipes[i-1]
                p=sequence(target['seed'],target['bpm'])
                current=sessions.read('midi')
                restored=sessions.write('midi',current['revisao'],dict(id=target['id'],seed=target['seed'],bpm=target['bpm'],projeto=p))
                res={'take':i,'receita':restored['dados'],'revisao':restored['revisao'],'versoes_preservadas':len(recipes)}
            if mesa=='edicao':
                op=d['operacao']
                if op not in ('cortar','remover_trecho','amostra'):raise ValueError()
                a=bounded(d['ini'],.25,1.35)
                b=bounded(d['fim'],.75,1.85)
                if b-a < .5:raise ValueError()
                key,out=alloc('edicao','wav')
                aplicar(op,str(initial),str(out),{'ini':a,'fim':b,'repeticoes':2})
                meta=sf.info(out)
                res={**keep(key,out,'Edição '+op),'operacao':op,'inicio_s':a,'fim_s':b,
                     'duracao_saida_s':meta.duration,'a_original':'/laboratorio/arquivo/demo',
                     'a_metadados':audio_info(initial),'b_metadados':audio_info(out)}
            if mesa in ('daw','dj'):
                if not ff:raise ValueError()
                if mesa=='daw':
                    g,p=d['ganhos'],d['panoramas']
                    if type(g) is not list or type(p) is not list or len(g)!=6 or len(p)!=6 or type(d['automacao']) is not bool:raise ValueError()
                    lanes=[(bounded(a,-48,-9),bounded(b,-1,1)) for a,b in zip(g,p)]
                else:
                    f=bounded(d['crossfade'],0,1);lanes=[(-14+20*np.log10(max(.01,1-f)),-.25),(-14+20*np.log10(max(.01,f)),.25)]
                with TemporaryDirectory(dir=root) as t:
                    sources=[]
                    for i,(gain,pan) in enumerate(lanes):
                        path=Path(t)/f'faixa-{i}.wav'
                        a,s=render(sequence(i+4,112,[48+i*3,52+i*3,55+i*3,60+i*3]))
                        if mesa=='daw' and d['automacao']:a=a*np.linspace(.2,1,a.size)
                        sf.write(path,a,s,subtype='PCM_16');sources.append((path,gain,pan))
                    key,out=alloc(mesa,'wav');mix.mixar(ff,sources,out)
                res=keep(key,out,'Mix sintético · '+mesa)
                res.update(faixas=len(lanes),controles=lanes,automacao=d.get('automacao',False))
            if mesa=='qualidade':
                if not ff or d['perfil'] not in ('original','hifi','vintage'):raise ValueError()
                key,out=alloc('qualidade','wav')
                m=quality.processar(ff,initial,out,modo='nivelar',perfil=d['perfil'],alvo=-26,teto=-6)
                res={**keep(key,out,'Nivelamento digital · '+d['perfil']),**m,'curva_EBU':curva(ff,out),'preflight_PCM_original':audio_info(initial),'vinil':'simulação digital, não mídia física'}
                res['calibracao_local']=calibration.classify(ref,m['antes'])
            if mesa=='beatbox':
                bpm=bounded(d['bpm'],70,170,(int,));seed=bounded(d['seed'],0,999999,(int,))
                raw=d['passos']
                if type(raw) is not str or not re.fullmatch(r'[01]{16}',raw) or '1' not in raw:raise ValueError()
                p={'bpm':bpm,'seed':seed,'compassos':1,'pads':[{'passos':[75*int(v) for v in raw] if j==0 else [0]*16,'ganho_db':-24} for j in range(6)]}
                a,m=loops.renderizar(ff,root,p)
                res={**write_wav('beatbox',a,m['taxa_hz']),**m}
                old=sessions.read('loops');res['revisao']=sessions.write('loops',old['revisao'],p)['revisao']
            if mesa=='extensao':
                seconds=bounded(d['segundos'],.25,3)
                mode=d['modo']
                if mode not in ('silencio','frase'):raise ValueError()
                before,rate=sf.read(initial,dtype='float32')
                size=round(seconds*rate)
                tail=np.zeros(size,dtype=np.float32)
                if mode=='frase':
                    melody,_=render(sequence(90,120,(67,65,62,60)))
                    n=min(size,melody.size)
                    tail[:n]=melody[:n]
                    fade=min(rate//25,n//2)
                    if fade:tail[n-fade:n]*=np.linspace(1,0,fade)
                cross=min(rate//20,size,len(before)) if mode=='frase' else 0
                if cross:
                    # 50 ms overlap followed by exact extension in frames.
                    w=np.linspace(0,1,cross,dtype=np.float32)
                    old=before[-cross:]*(1-w)+tail[:cross]*w
                    merged=np.concatenate((before[:-cross],old,tail[cross:],np.zeros(cross,dtype=np.float32)))
                else:merged=np.concatenate((before,tail))
                res={**write_wav('extensao',merged,rate),'modo':mode,'frames_original':len(before),
                     'frames_saida':len(merged),'crossfade_frames':cross,'a_original':'/laboratorio/arquivo/demo','generativo':False}
            if mesa=='tts':
                if not reports['FFmpeg']['flite'] or type(d['frase']) is not int or not 0<=d['frase']<=1:raise ValueError()
                phrase=('This is an original test for the audio studio.','The temporary studio is ready.')[d['frase']]
                key,out=alloc('locucao','wav')
                subprocess.run([ff,'-nostdin','-v','error','-f','lavfi','-i',f'flite=text={phrase}:voice=kal',
                                '-t','5','-af','volume=0.12,alimiter=limit=0.08:level=false','-c:a','pcm_s16le',str(out)],
                               capture_output=True,check=True,timeout=15)
                metrics=audio_info(out)
                if metrics['pico_amostral']>.081:raise ValueError()
                res={**keep(key,out,'Locução sintética en-US · kal'),'fala_generica':True,'idioma':'en-US','pcm':metrics,'motor':reports['FFmpeg']}
            if mesa=='pads':
                bpm=bounded(d['bpm'],70,170,(int,));seed=bounded(d['seed'],0,999999,(int,))
                matrix=d['grade']
                if type(matrix) is not list or len(matrix)!=16 or not all(type(r) is str and re.fullmatch(r'[01]{16}',r) for r in matrix):raise ValueError()
                hits=sum(r.count('1') for r in matrix)
                if not hits:raise ValueError()
                layers=[]
                for offset in (0,6,12):
                    group=[{'passos':[72*int(v) for v in matrix[j]] if j<16 else [0]*16,'ganho_db':-26-offset/6,
                            'balanco':(offset//6-1)*.35} for j in range(offset,offset+6)]
                    if not any(any(p['passos']) for p in group):continue
                    a,m=loops.renderizar(ff,root,{'bpm':bpm,'seed':seed+offset,'compassos':1,'pads':group})
                    layers.append(a)
                a=np.sum(layers,axis=0)
                peak=float(np.max(np.abs(a)))
                a*=min(1.,.2/max(1e-12,peak))
                res={**write_wav('pads',a,48000),'pads':16,'timbres_nativos':6,'eventos':hits,'passos_por_pad':16,
                     'originais':'variações por seed/pan/ganho, sem samples pessoais'}
                salvar_json(root/'grade_pads.json',dict(seed=seed,bpm=bpm,grade=matrix))
            if mesa=='projetos':
                verb=d['acao']; label=d['nome']; pid=bounded(d['pid'],0,999999,(int,)); aid=d['arquivo']
                if type(label) is not str or len(label)>80 or not isinstance(aid,str):raise ValueError()
                if verb=='listar':res={'projetos':projects_db.listar()}
                elif verb=='criar':res={'projeto':projects_db.criar(label)}
                elif verb in ('abrir','renomear','anexar','desanexar','exportar','apagar'):
                    if not projects_db.obter(pid):raise ValueError()
                    if verb=='abrir':res={'projeto':projects_db.obter(pid)}
                    elif verb=='renomear':res={'projeto':projects_db.renomear(pid,label)}
                    elif verb in ('anexar','desanexar'):
                        if aid not in catalog:raise ValueError()
                        fn=projects_db.add_item if verb=='anexar' else projects_db.remove_item
                        res={'projeto':fn(pid,'/laboratorio/arquivo/'+aid)}
                    elif verb=='exportar':
                        key,out=alloc('projeto','json')
                        salvar_json(out,{'schema':'orfeu.lab-project/1','projeto':projects_db.obter(pid)})
                        res=keep(key,out,'Projeto de laboratório · JSON')
                    else:
                        if label!='APAGAR':raise ValueError()
                        projects_db.apagar(pid);res={'apagado':pid}
                else:raise ValueError()
            if mesa=='dna':
                if not isinstance(d['fonte'],str):raise ValueError()
                res={'fonte':d['fonte'],**similar(d['fonte']),'apenas_sintetico':True}
            if mesa=='video':
                key,out=alloc('video','mp4')
                with TemporaryDirectory(dir=root) as t:meta=video(ff,Path(t)/'sample.wav',out)
                res={**meta,**keep(key,out,'Vídeo sintético com letras autorais')}
            if mesa=='asmr':
                seed=bounded(d['seed'],0,999999,(int,))
                a,m=smr.renderizar(ff,root,{'modo':'texturas','ruido':'rosa','ruido_db':-42,'tom_db':-48,'duracao':3,'fade':.5,'teto_db':-30,'seed':seed})
                if float(np.max(np.abs(a)))>0.04:raise ValueError()
                res={**write_wav('textura',a,48000),**m,'reproducao_automatica':False}
            if mesa=='palavras':
                name=d['rotulo']
                if type(name) is not str or not re.fullmatch(r'[A-Za-zÀ-ÿ0-9 _-]{1,48}',name):raise ValueError()
                res={'origem':'declaração do autor','fixture':'demo','conceito':name,'reconhecimento_automatico':False}
                associations.append(res)
                salvar_json(root/'associacoes.json',{'associacoes':associations})
            if mesa=='orquestrador':
                key,out=alloc('grafo','json');salvar_json(out,{'schema':'orfeu.lab-receipts/1','eventos':graph[:],'associacoes':associations[:],'grafo':{'nos':[{'id':'demo','tipo':'fixture'}]+[{'id':'evento:'+str(e['ordem']),'tipo':'recibo','rotulo':e['acao']} for e in graph],'arestas':[{'origem':'demo','destino':'evento:'+str(e['ordem']),'tipo':'contexto_de_laboratorio'} for e in graph]}})
                res=keep(key,out,'Grafo declarativo e recibos (sem GEP treinado)')
                res.update(eventos=len(graph),executa_grafo=False,ffmpeg=bool(ff),motor_neural=False)
            event(mesa,res.get('id','recibo'))
            return jsonify(mesa=mesa,escopo='fixture_autoral_isolada',**res)
        except (ValueError,TypeError):return jsonify(erro='Entrada inválida ou recurso não disponível nesta bancada.'),422
        except (RuntimeError,OSError,subprocess.SubprocessError):return jsonify(erro='Falha do motor nativo; nenhum resultado apresentado.'),503
    def dispatch(kind,payload):
        with app.test_client() as client:
            base='http://127.0.0.1:1'
            r=client.post('/laboratorio/'+kind,base_url=base,json=payload,
                        headers={'Origin':base,'X-Orfeu-Laboratorio':token,'X-Orfeu-Worker':worker_token})
            return (r.get_json() or {'erro':'Operação não habilitada.'}),r.status_code
    def withdraw(result):
        aid=result.get('id')
        with artifacts_lock:
            if not aid or aid not in catalog or aid=='demo':return False
            retired[aid]=catalog.pop(aid) # preserves file and receipt until the isolated session ends
            return True
    def restore(result):
        aid=result.get('id')
        with artifacts_lock:
            if aid not in retired:return False
            catalog[aid]=retired.pop(aid)
            return True
    jobs=LocalQueue(dispatch,withdraw,restore)
    app.extensions['orfeu_queue']=jobs
    @app.post('/laboratorio/fila')
    def enqueue():
        d=request.get_json(silent=True)
        allow={'timbre','triagem','musica','daw','qualidade','dj','beatbox','asmr','palavras','orquestrador','edicao','restaurar','extensao','tts','pads','projetos','dna','video'}
        if not isinstance(d,dict) or set(d)!={'mesa','entrada'} or not isinstance(d['mesa'],str) or d['mesa'] not in allow or type(d['entrada']) is not dict:
            return jsonify(erro='Entrada fora do escopo da fila.'),422
        try:return jsonify(jobs.submit(d['mesa'],d['entrada'])),202
        except ValueError:return jsonify(erro='Fila cheia.'),429
    @app.get('/laboratorio/tarefas')
    def history():
        return jsonify(tarefas=jobs.list())
    @app.get('/laboratorio/tarefas/<jid>')
    def job_state(jid):
        try:return jsonify(jobs.get(jid))
        except KeyError:abort(404)
    @app.post('/laboratorio/tarefas/<jid>/<verb>')
    def job_change(jid,verb):
        try:return jsonify(jobs.change(jid,verb))
        except KeyError:abort(404)
        except ValueError as ex:return jsonify(erro=str(ex)),409
    return app

if __name__=='__main__':
    with TemporaryDirectory(prefix='orfeu-redesign-') as tmp:
        app=app_for(tmp,shutil.which('ffmpeg'),os.environ.get('ORFEU_CALIBRATION_PROFILE'))
        with make_server('127.0.0.1',0,app) as server:
            print('http://127.0.0.1:'+str(server.server_port)+'/redesign/index.html',flush=True)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
            finally:app.extensions['orfeu_queue'].close()
