"""Typed banks and retained profile feedback; progress comes only from receipts."""
import hashlib,json,math,os,re,secrets,sqlite3,time
from pathlib import Path
from contextlib import closing
from flask import request,jsonify,send_file
SCHEMA="""
CREATE TABLE IF NOT EXISTS bank_assets(id TEXT PRIMARY KEY,source_sha TEXT NOT NULL,receipt_sha TEXT NOT NULL,kind TEXT NOT NULL,estimated_label TEXT NOT NULL,asset_sha TEXT NOT NULL,features TEXT NOT NULL,state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bank_aggregate_descriptors(asset_id TEXT PRIMARY KEY REFERENCES bank_assets(id),descriptor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,kind TEXT NOT NULL,state TEXT NOT NULL,cycle INTEGER NOT NULL DEFAULT 0,updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS samples(profile_id TEXT NOT NULL REFERENCES profiles(id),sha TEXT NOT NULL,ext TEXT NOT NULL,seconds REAL NOT NULL,state TEXT NOT NULL,authorized INTEGER NOT NULL,PRIMARY KEY(profile_id,sha));
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,profile_id TEXT NOT NULL REFERENCES profiles(id),action TEXT NOT NULL,cycle INTEGER NOT NULL,created REAL NOT NULL);
"""
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def connect(root):
    path=Path(root)/'dados_aprendizado'/'audio_banks_r32.sqlite3';path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=30);c.execute('PRAGMA foreign_keys=ON');c.executescript(SCHEMA);return c
def safe_audio(root,url):
    if not isinstance(url,str) or not re.fullmatch(r'/gerados/[^/\\?#]+\.(wav|mp3|flac|ogg|opus|m4a|aac|aiff?|wma|mp4|webm)',url,re.I):raise ValueError('Local audio required')
    d=Path(root)/'gerados'; p=d/Path(url).name
    if p.is_symlink() or not p.is_file() or p.resolve().parent!=d.resolve():raise ValueError('Local file invalid')
    return p
def ingest(root,job,receipt,bank_root=None):
    """Only verified mining results. No instrument or identity inferred from separation labels."""
    j=job;source=j['source_sha256'];rid=receipt['receipt_sha256']
    if j.get('authorization')!='explicit-selected-local-original' or j['state'] not in ('awaiting_validation','archived') or receipt['schema']!='orfeu-r15-mining/1' or receipt['source_sha256']!=source or rid!=j['receipt_sha256'] or not receipt['source_preserved'] or receipt['identity_confirmed'] is not False:raise ValueError('Mining receipt')
    if hashlib.sha256(json.dumps({k:v for k,v in receipt.items() if k!='receipt_sha256'},sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()!=rid or receipt['products']!=j['products']:raise ValueError('Receipt hash/product mismatch')
    if sha(safe_audio(root,j['url']))!=source:raise ValueError('Original changed')
    assets=[];aggregates=[]
    from audio_bank_descriptors_r32 import descriptors
    for x in receipt['products']:
        p=safe_audio(root,x['url']);h=sha(p)
        if h!=x['sha256'] or x['label'] not in ('vocals','drums','bass','guitar','piano','other'):raise ValueError('Product hash/label')
        kind='vocal_estimated' if x['label']=='vocals' else 'instrument_estimated'
        features={'rms':x['rms'],'duration_s':x['duration_s'],'speech_likely_source':j.get('speech_likely',False),'identity_confirmed':False,'rhythm_confirmed':False,'melody_confirmed':False}
        ident=digest([source,h,kind,x['label']])
        assets.append((ident,source,rid,kind,x['label'],h,json.dumps(features,sort_keys=True),'awaiting_review'))
        desc=descriptors(p);desc['estimated_label']=x['label'];desc['bank_state']='awaiting_review'
        aggregates.append((ident,json.dumps(desc,sort_keys=True,allow_nan=False)))
    if len(assets)!=6 or len({x[4] for x in assets})!=6:raise ValueError('Incomplete separation')
    with closing(connect(bank_root or root)) as c, c:
        for asset in assets:
            c.execute('INSERT OR IGNORE INTO bank_assets VALUES(?,?,?,?,?,?,?,?)',asset)
            if c.execute('SELECT * FROM bank_assets WHERE id=?',(asset[0],)).fetchone()!=asset:raise ValueError('Conflicting immutable artifact')
        c.executemany('INSERT OR IGNORE INTO bank_aggregate_descriptors VALUES(?,?)',aggregates)
        return len(assets)
def profile(c,i,kind):
    if kind not in ('voz','instrumento') or not re.fullmatch('[bvg]-[a-f0-9]{32}',i):raise ValueError('Perfil invalido')
    c.execute('INSERT OR IGNORE INTO profiles(id,kind,state,cycle,updated) VALUES(?,?,?,?,?)',(i,kind,'review',0,time.time()))
    row=c.execute('SELECT kind,state,cycle FROM profiles WHERE id=?',(i,)).fetchone()
    if row[0]!=kind:raise ValueError('Perfil divergente')
    return row
def feedback(root,i,kind,action):
    if action not in ('reject','retrain'):raise ValueError('Invalid action')
    with closing(connect(root)) as c,c:
        row=profile(c,i,kind);cycle=row[2]+1 if action=='retrain' or row[1]!='rejected' else row[2];state='rejected' if action=='reject' else 'awaiting_reference_validation'
        c.execute('UPDATE profiles SET state=?,cycle=?,updated=? WHERE id=?',(state,cycle,time.time(),i))
        c.execute('INSERT INTO events VALUES(?,?,?,?,?)',(secrets.token_hex(32),i,action,cycle,time.time()))
    return {'state':state,'cycle':cycle,'weights_trained':False,'training_running':False}
def profile_status(root,i,kind):
    with closing(connect(root)) as c:
        row=c.execute('SELECT kind,state,cycle FROM profiles WHERE id=?',(i,)).fetchone()
        if row and row[0]!=kind:raise ValueError('Perfil divergente')
        rows=[{'sha':h,'seconds':s,'state':st,'url':'/api/r32/profiles/'+i+'/audio/'+h,'authorized':bool(a)} for h,s,st,a in c.execute('SELECT sha,seconds,state,authorized FROM samples WHERE profile_id=? ORDER BY rowid',(i,))]
        return {'state':row[1] if row else 'unreviewed','cycle':row[2] if row else 0,'samples':rows,'weights_trained':False,'training_running':False,'learned':False}
def profile_flags(root):
    path=Path(root)/'dados_aprendizado'/'audio_banks_r32.sqlite3'
    if not path.is_file():return {}
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        return dict(c.execute('SELECT id,state FROM profiles'))
def status(root):
    with closing(connect(root)) as c:
        kinds=dict(c.execute('SELECT kind,count(*) FROM bank_assets GROUP BY kind'))
        source=c.execute('SELECT count(DISTINCT source_sha) FROM bank_assets').fetchone()[0]
        profiles=dict(c.execute('SELECT state,count(*) FROM profiles GROUP BY state'))
        ds=[json.loads(row[0]) for row in c.execute('SELECT descriptor FROM bank_aggregate_descriptors')]
        tempo=sum(x.get('tempo_bpm_estimated') is not None for x in ds)
        return {'sources_receipt_verified':source,'tracks_receipt_verified':sum(kinds.values()),'estimated':kinds,'aggregate_descriptors':len(ds),'estimated_tempos':tempo,'approved_identities':0,'learned_voices':0,'learned_instruments':0,'learned_rhythms':0,'learned_melodies':0,'profile_states':profiles,'mining_complete_for_verified_sources':bool(source),'training_state':'awaiting_profile_validation','weights_trained':False}
def register(app,root,inventory):
    root=Path(root);token=secrets.token_hex(32);samples_dir=root/'dados_aprendizado'/'profile_samples_r32'
    def item(i):
        rows,_=inventory();x=next((x for x in rows if x.get('candidate_id')==i),None)
        if not x or x.get('tipo') not in ('voz','instrumento'):raise ValueError('Perfil indisponivel')
        return x
    def valid():return request.remote_addr=='127.0.0.1' and request.headers.get('Origin')==request.host_url.rstrip('/') and request.headers.get('X-ORFEU-PROFILE-CSRF')==token
    @app.get('/api/r32/banks/status')
    def bank_status():
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        return jsonify(status(root))
    @app.get('/api/r32/profiles/<i>')
    def pstatus(i):
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        try:return jsonify({**profile_status(root,i,item(i)['tipo']),'csrf':token})
        except (ValueError,OSError):return jsonify(error='Perfil indisponivel'),404
    @app.post('/api/r32/profiles/<i>/feedback')
    def pfeedback(i):
        if not valid() or not request.is_json or request.content_length is None or request.content_length>4096:return jsonify(error='origem/token/contrato'),403
        try:
            d=request.get_json()
            if set(d)!={'action'}:raise ValueError('Contrato')
            return jsonify(feedback(root,i,item(i)['tipo'],d['action']))
        except (ValueError,OSError,KeyError,TypeError) as exc:return jsonify(error=str(exc)),422
    @app.post('/api/r32/profiles/<i>/sample')
    def psample(i):
        if not valid() or not request.content_length or request.content_length>35*1024*1024:return jsonify(error='origem/token/tamanho'),403
        tmp=None
        try:
            x=item(i);f=request.files.get('audio')
            if request.form.get('authorized')!='true' or not f:raise ValueError('Autorizacao e amostra obrigatorias')
            if x['tipo']=='voz' and request.form.get('speech_exclusive')!='true':raise ValueError('Confirme fala exclusiva sem canto/background')
            ext=Path(f.filename or '').suffix.lower()
            if ext not in ('.wav','.flac','.ogg','.mp3'):raise ValueError('Formato de amostra')
            samples_dir.mkdir(parents=True,exist_ok=True);folder=samples_dir/i;folder.mkdir(exist_ok=True)
            if folder.is_symlink() or folder.resolve().parent!=samples_dir.resolve():raise ValueError('invalid path')
            tmp=folder/(secrets.token_hex(16)+'.tmp'+ext);f.save(tmp)
            import soundfile as sf
            info=sf.info(tmp)
            if not 1<=info.duration<=180 or not 8000<=info.samplerate<=192000:raise ValueError('Duracao ou taxa invalida')
            h=sha(tmp);dest=folder/(h+ext)
            if dest.exists():
                if sha(dest)!=h:raise ValueError('Conflito')
                tmp.unlink();tmp=None
            else:os.replace(tmp,dest);tmp=None
            with closing(connect(root)) as c,c:
                profile(c,i,x['tipo'])
                c.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?)',(i,h,ext,info.duration,'awaiting_review',1))
            return jsonify(profile_status(root,i,x['tipo']))
        except (ValueError,OSError,RuntimeError,TypeError) as e:return jsonify(error=str(e)[:200]),422
        finally:
            if tmp and tmp.is_file():tmp.unlink()
    @app.get('/api/r32/profiles/<i>/audio/<h>')
    def paudio(i,h):
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        try:
            item(i)
            if not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('hash')
            with closing(connect(root)) as c:
                x=c.execute('SELECT ext FROM samples WHERE profile_id=? AND sha=?',(i,h)).fetchone()
            if x is None:raise ValueError('sample')
            f=samples_dir/i/(h+x[0]);assert f.resolve().is_relative_to(samples_dir.resolve()) and not f.is_symlink() and sha(f)==h
            return send_file(f,conditional=True)
        except (OSError,ValueError,AssertionError):return jsonify(error='sample'),404
