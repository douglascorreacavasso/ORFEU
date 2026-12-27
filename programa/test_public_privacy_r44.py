"""Privacy-neutral source migration and local-case configuration checks."""
import tempfile, sqlite3, json
from contextlib import closing
from pathlib import Path
import audio_knowledge_r35 as k
import voice_tri_r30 as v

with tempfile.TemporaryDirectory(prefix='orfeu-private-contract-qa-') as d:
    root=Path(d)
    k.init(root)
    sample=next(x for x in k.ENTRIES if x[0]=='ffmpeg-eq')
    with closing(sqlite3.connect(k.dbpath(root))) as c, c:
        c.execute("UPDATE concepts SET recipe=?,implementation_state=? WHERE id=?",('local fixture annotation','local fixture state',sample[0]))
    k.init(root)
    with closing(sqlite3.connect(k.dbpath(root))) as c, c:
        row=c.execute("SELECT * FROM concepts WHERE id=?",(sample[0],)).fetchone()
        assert row[:5]==tuple(sample[:5]) and row[5:]==('local fixture annotation','local fixture state')
    assert v.collect(root)['compared']==0
    config={'schema':'orfeu-tri-voice-local-case/1','conditioning_reference_sha':'a'*64,'conditioning_label':'synthetic conditioning','target_label':'synthetic holdout','engine_dirs':{'Qwen3-TTS':'qwen-fixture','VoxCPM2':'vox-fixture'},'independent_target_flag':'synthetic_independent'}
    p=root/'LOCAL-CASE-CONTRACT.json'; p.write_text(json.dumps(config),encoding='utf8')
    assert v.local_case_contract(root)==config
    config['engine_dirs']['Qwen3-TTS']='../../escape'
    p.write_text(json.dumps(config),encoding='utf8')
    try: v.local_case_contract(root)
    except (ValueError,AssertionError): pass
    else: raise AssertionError('path traversal accepted')
print('privacy-neutral contract tests passed')
