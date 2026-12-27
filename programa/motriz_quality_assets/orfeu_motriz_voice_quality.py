"""Native MOTRIZ R3 adapter for ORFEU's authorized speech comparison.
No synthesis or automatic identity approval. Uses pinned source, receipts and native executor.
"""
from pathlib import Path
import hashlib,json,wave,base64,os,subprocess
R=Path(__file__).resolve().parent
SLUGS=('comparar-voz-janelas','alinhar-voz-dtw','perfil-pitch-f0','perfil-timbre-espectral','comparar-inteligibilidade','gate-qualidade-voz','curadoria-referencia-voz')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def load_manifest():
    p=R/'ADAPTER-PINS.json';d=json.loads(p.read_text('utf8'))
    if digest({k:v for k,v in d.items() if k!='manifest_sha'})!=d['manifest_sha']:raise ValueError('manifest hash')
    return d
def checked(path,root,expected):
    p=Path(path).resolve();r=Path(root).resolve()
    if not p.is_file() or not p.is_relative_to(r) or sha(p)!=expected:raise ValueError('arquivo fora de raiz ou hash divergente')
    return p
def pcm(p):
    with wave.open(str(p),'rb') as w:
        if w.getsampwidth()!=2 or not 8000<=w.getframerate()<=48000 or not 1<=w.getnchannels()<=2 or w.getnframes()/w.getframerate()>12:raise ValueError('PCM16 8-48kHz, max 12s, 1-2 canais')
        return {'pcm16_b64':base64.b64encode(w.readframes(w.getnframes())).decode(),'sr':w.getframerate(),'channels':w.getnchannels()}
def run(slug,e):
    d=load_manifest();exe=Path(os.environ['LOCALAPPDATA'])/'Programs/MOTRIZ/MOTRIZ.exe'
    if sha(exe)!=d['executor_sha']:raise ValueError('MOTRIZ executor divergente; revalidar')
    motor=R/'motores'/slug/'0.1.0'
    if any(sha(motor/n)!=h for n,h in d['motors'][slug].items()):raise ValueError('motor divergente')
    r=subprocess.run([str(exe),'--motriz-executor',str(motor)],input=json.dumps({'lote':[{'entrada':e,'parametros':{}}]}).encode(),capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode!=0:raise RuntimeError('executor falhou')
    v=json.loads(r.stdout.decode('utf8').strip().splitlines()[-1])['resultados'][0]
    if not v['ok'] or 'erro' in v['saida']:raise ValueError('motor rejeitou: '+str(v['saida']))
    return v['saida']
def compare(*,reference,candidate,reference_root,candidate_root,reference_sha,candidate_sha,asr_receipt,asr_root,asr_sha,expected_text,authorized,speech_only,asr_independent_verified_by_caller,feedback_humano='pendente'):
    if authorized is not True or speech_only is not True:raise ValueError('somente fala exclusiva autorizada')
    ref=checked(reference,reference_root,reference_sha);cand=checked(candidate,candidate_root,candidate_sha);a=checked(asr_receipt,asr_root,asr_sha);q=json.loads(a.read_text('utf8'))
    if q['reference_sha']!=reference_sha or q['candidate_sha']!=candidate_sha or q['expected_text']!=expected_text:raise ValueError('recibo ASR divergente')
    if asr_independent_verified_by_caller is not True:raise ValueError('ASR independente nao verificada pelo chamador')
    pair={'referencia':pcm(ref),'candidato':pcm(cand),'autorizado':True}
    out={s:run(s,{**pair,'janela_s':1} if s=='comparar-voz-janelas' else pair) for s in SLUGS[:4]}
    out['comparar-inteligibilidade']=run('comparar-inteligibilidade',{'texto_esperado':expected_text,'texto_asr':q['text'],'asr_independente_declarado':True,'autorizado':True})
    w=out['comparar-voz-janelas'];f=out['perfil-pitch-f0']['delta_st'];m={'wer':out['comparar-inteligibilidade']['wer'],'f0_delta_abs_st':abs(f) if f is not None else None,'timbre_cosseno':out['perfil-timbre-espectral']['cosseno'],'razao_duracao':w['duracao_cand_s']/w['duracao_ref_s'],'dtw_custo':out['alinhar-voz-dtw']['custo_medio'],'janelas_sem_par':w['janelas_sem_par'],'clipping_max':max((r[k]['clip_fraction'] for r in w['janelas'] for k in ('referencia','candidato') if r[k]),default=None)}
    m.update({k:w[k] for k in ('f0_pior_janela_abs_st','timbre_pior_janela','rms_pior_janela_abs_db','segundos_sem_par','janelas_fala_sem_medida')})
    out['gate-qualidade-voz']=run('gate-qualidade-voz',{'medidas':m,'asr_independente_declarado':True,'feedback_humano':feedback_humano,'origem':asr_sha,'autorizado':True})
    for p,h in ((ref,reference_sha),(cand,candidate_sha),(a,asr_sha)):
        if sha(p)!=h:raise ValueError('artefato mudou durante comparacao')
    z={'schema':'motriz.voice-quality-receipt/3','reference_sha':reference_sha,'candidate_sha':candidate_sha,'asr_receipt_sha':asr_sha,'executor_sha':load_manifest()['executor_sha'],'motor_manifest_sha':load_manifest()['manifest_sha'],'measures':m,'outputs':out,'identity_certified':False,'fidelity_certified':False,'promotion_allowed':False}
    z['receipt_sha256']=digest(z);return z
