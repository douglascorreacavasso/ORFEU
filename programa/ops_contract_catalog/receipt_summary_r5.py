"""Read-only aggregate receipt bridge. Optional explicitly configured local audit; no media, DB mutation, inference or training."""
import os,json,pathlib,hashlib,re
def summary(root=None):
    path=os.environ.get('ORFEU_R5_RECEIPT_AUDIT','');pin=os.environ.get('ORFEU_R5_RECEIPT_AUDIT_SHA','').lower()
    if root is not None and not path:
        from rms_status_r5 import config
        ref=config(root).get('r4',{})
        if isinstance(ref,dict):path=ref.get('path','');pin=str(ref.get('sha256','')).lower()
    if not path or not re.fullmatch(r'[0-9a-f]{64}',pin):return {'available':False,'reason':'No explicit verified receipt audit configured.'}
    try:
        p=pathlib.Path(path)
        if not p.is_absolute() or p.is_symlink() or not p.is_file() or p.stat().st_size>4*1024*1024:raise ValueError('path')
        raw=p.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('sha256')
        j=json.loads(raw.decode('utf-8-sig'))
        for k in ('unique_processed','processed_valid_sha_count','duplicate_links_matching_sha'):
            if type(j.get(k)) is not int or not 0<=j[k]<=10000000:raise ValueError('counts')
        if j['unique_processed']!=j['processed_valid_sha_count'] or j.get('R4_stable') is not True or not re.fullmatch(r'[0-9a-f]{64}',j.get('R4_db_sha256','')):raise ValueError('not verified receipt')
        return {'available':True,'scope':'historical technical receipts, read-only; not current job or weights/training','audit_sha256':pin,'r4_db_sha256':j['R4_db_sha256'],'unique_processed':j['unique_processed'],'verified_sha':j['processed_valid_sha_count'],'duplicates_linked':j['duplicate_links_matching_sha'],'coverage':{k:v for k,v in j.get('R4_coverage',{}).items() if type(v) is int and 0<=v<=10000000},'training':False,'current_execution':False}
    except (OSError,ValueError,TypeError,UnicodeError):return {'available':False,'reason':'Audit unavailable or not verified; no imported counts.'}
