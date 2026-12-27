from pathlib import Path
import os,sys,time,json,hashlib,threading,sqlite3,wave,struct,random,subprocess,shutil
import psutil
from flask import Flask
import tempfile
from contextlib import closing
S=Path(__file__).resolve().parent;_tmp=tempfile.TemporaryDirectory(prefix='orfeu-lazy-r44-qa-',ignore_cleanup_errors=True);B=Path(_tmp.name)
Q=B/'qa-backend-r2';Q.mkdir(exist_ok=False)
fixture_root=Q/'actual-native-data';fixture_root.mkdir();(fixture_root/'orfeu_dados.json').write_text('{"schema":1}',encoding='utf8')
os.environ['ORFEU_DATA_DIR']=str(fixture_root);sys.path[:0]=[str(S)]
import lazy_import_r44 as lazy
from rms_incremental_r13 import Queue as NativeTech
from biblioteca import listar,add_som
from imageio_ffmpeg import get_ffmpeg_exe
ff=get_ffmpeg_exe();checks={}
def ck(k,v):checks[k]=bool(v);assert v,k
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def wait(q,timeout=20):
 deadline=time.monotonic()+timeout
 while q.status()['worker_live'] and time.monotonic()<deadline:time.sleep(.1)
 assert not q.status()['worker_live'],q.status()
 return q.status()
# Metadata-only load: 1,500 distinct fake paths, 0 source content opens/copies.
bulkdir=Q/'metadata-only';bulkdir.mkdir()
paths=[]
for j in range(1500):
 p=bulkdir/f'entry-{j:04}.wav';p.write_bytes(b'QA metadata only');paths.append(str(p))
q=lazy.Queue(Flask('bulk'),Q/'bulk-db',lambda:ff,catalog_list=lambda:[],catalog_add=lambda *a,**k:None,guard=lambda:None,mode='technical')
oldsha=lazy.sha_file
def forbidden(*a,**kw):raise AssertionError('content read during selection')
lazy.sha_file=forbidden
mem0=psutil.Process().memory_info().rss;t=time.perf_counter();r=q.selected(paths,'Grupo QA');elapsed=time.perf_counter()-t;delta=psutil.Process().memory_info().rss-mem0
lazy.sha_file=oldsha
ck('1500_metadata_only_no_media_copy',r['added']==1500 and r['media_bytes_read']==0 and r['copied']==0 and not list(q.out.iterdir()))
ck('bulk_latency_bounded',elapsed<20 and delta<64*2**20)
ck('duplicate_paths_dedup_no_sha',q.selected(paths,'Grupo QA')['duplicate_paths']==1500 and q.status()['total']==1500)
ck('page_limit_bounded',len(q.status(0,50)['rows'])==50 and len(q.status(2,999)['rows'])==100 and 'path' not in q.status()['rows'][0] and 'sha' not in q.status()['rows'][0])
with closing(sqlite3.connect(q.db)) as c, c:ck('no_source_hash_at_selection',c.execute('SELECT COUNT(*) FROM entries WHERE sha IS NOT NULL').fetchone()[0]==0)
q2=lazy.Queue(Flask('bulk-reopen'),Q/'bulk-db',lambda:ff,catalog_list=lambda:[],catalog_add=lambda *a,**k:None,guard=lambda:None,mode='technical')
ck('persist_metadata_after_reopen',q2.status()['counts']['pending']==1500)
q2.cancel_pending();ck('cancel_pending_only',q2.status()['counts']['cancelled']==1500 and not list(q2.out.iterdir()))
# Pause and resource guard with metadata-only synthetic control callback; no fake production proof.
q3=lazy.Queue(Flask('control'),Q/'control-db',lambda:ff,catalog_list=lambda:[],catalog_add=lambda *a,**k:None,guard=lambda:None,mode='technical')
q3.selected(paths[:3]);q3._available=lambda:None;entered=threading.Event();release=threading.Event();seen=[]
def fake_process(row):
 seen.append(row['id']);entered.set();release.wait(5);q3.update(row['id'],state='complete',stage='fixture_control_only')
q3._process=fake_process;q3.start();assert entered.wait(5);q3.pause();release.set();st=wait(q3)
ck('pause_finishes_current_without_next',len(seen)==1 and st['mode']=='paused' and st['counts']['pending']==2)
q3.start();st=wait(q3);ck('resume_remaining_serial',len(seen)==3 and st['mode']=='complete')
q4=lazy.Queue(Flask('guard'),Q/'guard-db',lambda:ff,catalog_list=lambda:[],catalog_add=lambda *a,**k:None,guard=lambda:None,mode='technical')
q4.selected(paths[:2]);q4._available=lambda:(_ for _ in ()).throw(RuntimeError('fixture unavailable'));q4.start();st=wait(q4)
ck('resource_wait_no_content_or_claim',st['mode']=='resource_wait' and st['counts']['pending']==2 and not list(q4.out.iterdir()))
# Two real non-musical fixture sources processed via actual native RMS queue and catalog,
# plus a same-byte alias, changed and missing fixtures. No Demucs/GPU workload.
media=Q/'authorized-fixtures';media.mkdir()
wav=media/'fixture-noise.wav';rng=random.Random(44)
with wave.open(str(wav),'wb') as w:
 w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b''.join(struct.pack('<h',rng.randint(-1200,1200)) for _ in range(24000)))
video=media/'fixture-noise-video.mp4'
subprocess.run([ff,'-nostdin','-hide_banner','-loglevel','error','-threads','1','-f','lavfi','-i','color=c=black:s=32x32:r=10','-i',str(wav),'-map','0:v:0','-map','1:a:0','-t','1.3','-c:v','mpeg4','-c:a','aac',str(video)],check=True,timeout=40,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
alias=media/'fixture-duplicate.wav';shutil.copy2(wav,alias)
missing=media/'fixture-missing.wav';missing.write_bytes(b'QA missing');changed=media/'fixture-changed.wav';changed.write_bytes(b'QA changed')
pre={str(p):lazy.sha_file(p) for p in (wav,video,alias)}
app=Flask('native-real');native=NativeTech(fixture_root,lambda:ff)
# Isolated QA has an empty history; native technical decode/measurement still executes.
# No historical receipt is fabricated or copied into production.
native.history.summary={'available':True,'scope':'isolated test with no historical samples'};app.extensions['rms_incremental']=native
q=lazy.register(app,fixture_root,lambda:ff,catalog_list=listar,catalog_add=add_som,guard=lambda:None,mode='technical')
r=q.selected([str(x) for x in (wav,video,alias,missing,changed)],'QA original local')
ck('native_queue_selection_metadata_only',r['added']==5 and not list(q.out.iterdir()) and len(listar())==0)
missing.unlink();changed.write_bytes(b'QA now changed more bytes')
client=app.test_client();base='http://127.0.0.1:15151';get=lambda:client.get('/api/r44/lazy/status',base_url=base).get_json()
status=get();token=status['csrf']
def command(action):return client.post('/api/r44/lazy/command',base_url=base,headers={'Origin':base,'X-ORFEU-LAZY-CSRF':token},json={'action':action,'confirmed':True})
ck('no_arbitrary_path_post',client.post('/api/r44/lazy/command',base_url=base,headers={'Origin':base,'X-ORFEU-LAZY-CSRF':token},json={'action':'start','confirmed':True,'path':str(wav)}).status_code==400)
ck('csrf_required',client.post('/api/r44/lazy/command',base_url=base,json={'action':'start','confirmed':True}).status_code==403)
ck('native_start_real_http_command',command('start').status_code==200)
st=wait(q,90);print('native final',json.dumps({'mode':st['mode'],'counts':st['counts'],'stages':[x['stage'] for x in st['rows']]},ensure_ascii=True),flush=True)
ck('two_real_native_processed',st['counts'].get('complete')==2 and st['counts'].get('duplicate')==1 and st['counts'].get('missing')==1 and st['counts'].get('changed')==1)
ck('only_two_materialized_originals',len(list(q.out.iterdir()))==2 and len(listar())==2)
nat=native.status();ck('native_two_real_receipts',nat['counts'].get('complete')==2 and len(nat['items'])==2 and all(x['metrics']['no_training'] and x['metrics']['no_audio_output'] and x['metrics']['receipt_sha256'] for x in nat['items']))
ck('raw_originals_unchanged',all(lazy.sha_file(Path(p))==h for p,h in pre.items()))
ck('video_native_audio_probe',any((x.get('source_metadata') or {}).get('audio_probe')=='first_frame_decoded' for x in listar()))
ck('persistent_receipt_sha_reuse',len({x['receipt'] for x in st['rows'] if x['receipt']})==2)
ck('source_no_paths_public',not any('path' in x for x in st['rows']))
with closing(sqlite3.connect(q.db)) as c, c:ck('sqlite_integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
# Include real numeric measurements only, no private metadata or waveform.
proof={'candidate_only':True,'bulk_entries':1500,'bulk_seconds':elapsed,'bulk_rss_delta_bytes':delta,'metadata_only_reads':0,'copied_at_selection':0,'native_real_technical_receipts':[{'duration':x['metrics']['duration'],'rms':x['metrics']['rms_mean_dbfs_s16'],'receipt_sha256':x['metrics']['receipt_sha256']} for x in nat['items']],'native_final_counts':st['counts'],'originals_preserved':True,'native_separation_not_executed_in_qa':True,'fixture_only_control':True,'checks':checks,'passed':all(checks.values())}
write(Q/'PROOF-LAZY-BACKEND.json',proof);print(json.dumps(proof,ensure_ascii=True))
