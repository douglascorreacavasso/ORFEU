"""Synthetic contract tests, with an optional locally pinned receipt readback.
Never publish the optional real receipt, plan, manifest, database or output.
"""
import argparse, hashlib, json, pathlib, sqlite3, tempfile
from acoustic_pulses import AcousticPulse
from stem_observation import StemObservationStore, prepare, MARKER, STEMS

def blob(d):
    raw=json.dumps(d,sort_keys=True,allow_nan=False).encode();return raw,hashlib.sha256(raw).hexdigest()

def fixture(edit=None):
    src="a"*64
    plan,pp=blob({"schema":"orfeu-r5-quality-plan/1","jobs":[{"id":1,"source_sha256":src,"state":"reused","duration_s":100}]})
    man,mp=blob({"schema":"orfeu.approved-metric-review/1","source_authorization":"Previously authorized local ORFEU corpus, numeric analysis metadata only","rows":[{"source_id":1,"source_media_sha256":src,"eligibility":"eligible_partial"}]})
    r={"schema":"orfeu-native-demucs-cuda-local-features/1","ok":True,"source_id":1,"source_sha256":src,
       "quality_plan_sha256":pp,"source_authorized_manifest_sha256":mp,"model_sha256":"b"*64,"source_pin":"c"*64,
       "excerpt_offset_s":20,"excerpt_duration_requested_s":8,"decoded_window":[{"duration_s":8,"sr":44100,"channels":2}],"sample_rate":44100,
       "rms":{k:(i+1)/100 for i,k in enumerate(STEMS)},"forward_devices":[{"input_device":"cuda:0","parameter_device":"cuda:0"}],
       "training":False,"production_graph_write":False,"network":False,"audio_output":False,
       "source_stat_verified_before":True,"source_sha_verified_after":True,"source_stat_verified_after":True,
       "cached_weight_sha_verified_after":True,"no_stems_persisted":True,"external_attempts_blocked":[]}
    if edit:edit(r)
    raw,pin=blob(r);return raw,pin,plan,pp,man,mp

def run(args,root):
    root=pathlib.Path(root);root.mkdir(parents=True,exist_ok=True);(root/MARKER).write_text("isolated candidate")
    db=root/"stem-observation.sqlite";p=AcousticPulse(db)
    with p.db() as c:before=c.execute("select * from acoustic_edges order by src,dst").fetchall()
    store=StemObservationStore(root,db);first=store.record(*args);again=store.record(*args)
    obs,_=prepare(*args)
    with p.db() as c:
        after=c.execute("select * from acoustic_edges order by src,dst").fetchall()
        row=c.execute("select drums,bass,other,vocals,guitar,piano from acoustic_stem_observations").fetchone()
        count=c.execute("select count(*) from acoustic_stem_observations").fetchone()[0]
        jobs=c.execute("select count(*),receipt from acoustic_jobs").fetchone()
    graph=json.loads(jobs[1])
    checks={"first_new":not first["idempotent"],"replay_idempotent":again["idempotent"],
            "same_native_graph_receipt":first["graph_receipt_sha"]==again["graph_receipt_sha"],
            "typed_readback":row==tuple(obs["rms"][k] for k in STEMS),
            "one_observation":count==1,"one_native_job":jobs[0]==1,
            "edges_unchanged":before==after,"coverage_only":set(graph["metrics"])=={"duration_s","amostra_s","segment_count","segment_coverage"},
            "native_review_only":graph["state"]=="candidate_review_only" and graph["training"] is False and graph["audio_generated"] is False,
            "no_weights_or_training":first["training"] is False and first["weights_changed"] is False}
    return checks,store

def rejected(fn):
    try:fn()
    except ValueError:return True
    return False

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for flag in ("receipt","plan","manifest","receipt-pin","plan-pin","manifest-pin","private-root"):
        p.add_argument("--"+flag)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        good=fixture();checks,store=run(good,tmp)
        checks["wrong_pin"]=rejected(lambda:prepare(good[0],"d"*64,*good[2:]))
        for key,edit in {"wrong_stem":lambda r:r["rms"].update({"band_energy_1":.2}),
                "negative_stem":lambda r:r["rms"].update({"drums":-1}),
                "training_claim":lambda r:r.update(training=True),
                "audio_output":lambda r:r.update(audio_output=True),
                "cpu_forward":lambda r:r.update(forward_devices=[{"input_device":"cpu","parameter_device":"cpu"}]),
                "extra_window":lambda r:r["decoded_window"].append(r["decoded_window"][0]),
                "outside_window":lambda r:r.update(excerpt_offset_s=99),
                "identity_conflict":lambda r:r["rms"].update({"drums":.333})}.items():
            bad=fixture(edit);checks[key]=rejected(lambda:store.record(*bad))
        checks["unmarked_root_rejected"]=rejected(lambda:StemObservationStore(pathlib.Path(tmp)/"unmarked",pathlib.Path(tmp)/"x.sqlite"))
        assert all(checks.values()),checks
        print(json.dumps({"synthetic_checks":checks,"passed":sum(checks.values()),"total":len(checks)}))
    if a.receipt:
        required=(a.plan,a.manifest,a.receipt_pin,a.plan_pin,a.manifest_pin,a.private_root)
        assert all(required)
        inputs=(pathlib.Path(a.receipt).read_bytes(),a.receipt_pin,pathlib.Path(a.plan).read_bytes(),a.plan_pin,pathlib.Path(a.manifest).read_bytes(),a.manifest_pin)
        checks,_=run(inputs,a.private_root);assert all(checks.values()),checks
        print(json.dumps({"private_observation_checks":checks,"passed":sum(checks.values()),"total":len(checks),"private_feature_values_printed":False}))

