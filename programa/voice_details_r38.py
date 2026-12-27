"""Persistent voice dossier, private notes and immutable measured evidence, not model approval."""
import json,sqlite3,hashlib,time,re
from contextlib import closing
from audio_banks_r32 import connect,profile,digest
SCHEMA="""
CREATE TABLE IF NOT EXISTS voice_detail_notes(profile_id TEXT PRIMARY KEY REFERENCES profiles(id),revision INTEGER NOT NULL,notes TEXT NOT NULL,updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS voice_detail_history(profile_id TEXT NOT NULL REFERENCES profiles(id),revision INTEGER NOT NULL,notes TEXT NOT NULL,updated REAL NOT NULL,PRIMARY KEY(profile_id,revision));
CREATE TABLE IF NOT EXISTS voice_detail_evidence(id TEXT PRIMARY KEY,profile_id TEXT NOT NULL REFERENCES profiles(id),kind TEXT NOT NULL,payload TEXT NOT NULL,source_sha TEXT NOT NULL,created REAL NOT NULL);
"""
FIELDS=('vocal_presentation','interpretation','emotions','timbre','cadence','effects','observations')
PRESENTATIONS=('','masculina','feminina','androgina','outra')
def empty():return {k:'' for k in FIELDS}
def start(c):c.executescript(SCHEMA)
def read(root,i):
    with closing(connect(root)) as c:
        start(c)
        row=c.execute('SELECT revision,notes FROM voice_detail_notes WHERE profile_id=?',(i,)).fetchone()
        return {'revision':row[0] if row else 0,'notes':{**empty(),**json.loads(row[1])} if row else empty(),'evidence':[{'id':x[0],'kind':x[1],'payload':json.loads(x[2]),'source_sha':x[3]} for x in c.execute('SELECT id,kind,payload,source_sha FROM voice_detail_evidence WHERE profile_id=? ORDER BY created,id',(i,))], 'weights_trained':False}
def save(root,i,notes,expected_revision):
    if type(expected_revision) is not int or expected_revision<0 or not isinstance(notes,dict) or set(notes)!=set(FIELDS) or any(not isinstance(v,str) or len(v)>4000 or any(ord(ch)<32 and ch not in '\n\t\r' for ch in v) for v in notes.values()):raise ValueError('Detalhes invalidos')
    if notes['vocal_presentation'] not in PRESENTATIONS:raise ValueError('Apresentacao vocal invalida')
    payload=json.dumps(notes,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    with closing(connect(root)) as c:
        start(c)
        with c:
            profile(c,i,'voz')
            q=c.execute('SELECT revision,notes FROM voice_detail_notes WHERE profile_id=?',(i,)).fetchone()
            cur=q[0] if q else 0
            if cur!=expected_revision:raise ValueError('Detalhes foram alterados; recarregue')
            if q and q[1]==payload:return cur
            rev=cur+1;now=time.time()
            c.execute('INSERT INTO voice_detail_history VALUES(?,?,?,?)',(i,rev,payload,now))
            c.execute('INSERT INTO voice_detail_notes VALUES(?,?,?,?) ON CONFLICT(profile_id) DO UPDATE SET revision=excluded.revision,notes=excluded.notes,updated=excluded.updated',(i,rev,payload,now))
    return rev
def evidence(root,i,kind,payload,source_sha):
    if kind not in ('measured_acoustics','user_hypothesis','training_result','human_feedback') or not re.fullmatch('[a-f0-9]{64}',source_sha):raise ValueError('Evidence')
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    ident=digest([i,kind,source_sha,payload])
    with closing(connect(root)) as c:
        start(c)
        with c:
            profile(c,i,'voz')
            c.execute('INSERT OR IGNORE INTO voice_detail_evidence VALUES(?,?,?,?,?,?)',(ident,i,kind,raw,source_sha,time.time()))
            assert c.execute('SELECT profile_id,kind,payload,source_sha FROM voice_detail_evidence WHERE id=?',(ident,)).fetchone()==(i,kind,raw,source_sha)
    return ident
