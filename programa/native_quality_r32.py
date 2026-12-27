"""Native ORFEU-to-MOTRIZ quality bridge. No generation, no automatic promotion."""
import importlib.util,hashlib,json,sqlite3
from pathlib import Path
from contextlib import closing
from audio_banks_r32 import connect,sha
ASSET=Path(__file__).resolve().parent/'motriz_quality_assets'
PIN='da34c5f5b6e5c321ca2d785d89f1d888ad4cf6bd7bc16f359bc4e8d58e2da1a0'
def load():
    p=ASSET/'orfeu_motriz_voice_quality.py'
    if not p.is_file() or sha(p)!=PIN:raise ValueError('MOTRIZ adapter not pinned')
    sp=importlib.util.spec_from_file_location('motriz_quality_pinned_r32',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.load_manifest();return m
def compare_and_record(root,**contract):
    m=load();receipt=m.compare(**contract)
    ident=receipt['receipt_sha256'];check=dict(receipt);check.pop('receipt_sha256')
    if m.digest(check)!=ident or receipt['promotion_allowed'] is not False:raise ValueError('MOTRIZ receipt invalid')
    with closing(connect(root)) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS motriz_quality_receipts(id TEXT PRIMARY KEY,reference_sha TEXT NOT NULL,candidate_sha TEXT NOT NULL,receipt TEXT NOT NULL)')
        payload=json.dumps(receipt,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        c.execute('INSERT OR IGNORE INTO motriz_quality_receipts VALUES(?,?,?,?)',(ident,receipt['reference_sha'],receipt['candidate_sha'],payload))
        if c.execute('SELECT receipt FROM motriz_quality_receipts WHERE id=?',(ident,)).fetchone()!=(payload,):raise ValueError('Receipt collision')
    # Keep the signed quality receipt unchanged; separately persist the microanalysis.
    from native_micro_r37 import record,failure
    try:record(root,receipt,contract)
    except (OSError,ValueError,RuntimeError,ImportError,sqlite3.Error) as ex:failure(root,ident,ex)
    return receipt
def status(root):
    try:m=load();available=True
    except (ValueError,OSError,ImportError):available=False
    with closing(connect(root)) as c:
        tabs={t[0] for t in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        count=c.execute('SELECT count(*) FROM motriz_quality_receipts').fetchone()[0] if 'motriz_quality_receipts' in tabs else 0
    from native_micro_r37 import state
    return {'adapter_pinned':available,'quality_receipts':count,'certified':False,'scope':'authorized speech only','internal_micro':state(root)}
def registrar(app,root):
    from flask import request,jsonify
    @app.get('/api/r32/voice/quality/status')
    def quality_status():
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        return jsonify(status(root))
