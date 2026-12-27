"""Opt-in local stock speech. No downloads, cloning, lyrics or music."""
import hashlib,json,math,os,re,threading,io,wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from roteiro_draft_r5 import validate
STOCK=("pt_BR-faber-medium","pt_BR-edresson-low")
PINS={"pt_BR-faber-medium":{"model":"858555e3a064209c57088fe6bd70c4c3dc54d03eaa00c45d5ecaf43a33f95aa7","config":"7e694de195ae3fc36dd732c445eb04fb49b649854893cb5506b978f0d50a1d6f"},"pt_BR-edresson-low":{"model":"de4cecee38b30bb1a6378a337af605d59f0c377df702c6a6752870db8991cd84","config":"f138992d2e777d1e3aa0bbb14c2d324307b0f342c1bcf20978765b3bea506c56"}}
SR=24000
LOCK=threading.Lock()
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf8")
def guard():
    import psutil
    if psutil.cpu_percent(.2)>=65 or psutil.virtual_memory().available<8*2**30:
        raise RuntimeError("resource guard")
class Engine:
    def __init__(self, models, output):
        self.models=Path(models).resolve(strict=True)
        self.output=Path(output).resolve(strict=True)
        self.cache={}
    def pins(self,key):
        if key not in STOCK: raise ValueError("stock profile only")
        files=[self.models/(key+s) for s in (".onnx",".onnx.json")]
        if any(not p.is_file() or p.is_symlink() or p.resolve().parent!=self.models for p in files):
            raise RuntimeError("stock model unavailable")
        found={"model":digest(files[0]),"config":digest(files[1])}
        if found!=PINS[key]:raise RuntimeError("unapproved model hash")
        return found
    def speak(self,text,key,rate,expression,gain,pin):
        from piper import PiperVoice,SynthesisConfig
        guard()
        if self.pins(key)!=pin:raise RuntimeError("stock model changed")
        if key not in self.cache:
            self.cache[key]=PiperVoice.load(self.models/(key+".onnx"),use_cuda=False)
        if self.pins(key)!=pin:raise RuntimeError("stock model changed")
        cfg=SynthesisConfig(length_scale=rate,noise_scale=expression,noise_w_scale=expression,normalize_audio=True,volume=1.0)
        b=io.BytesIO()
        with wave.open(b,"wb") as w:self.cache[key].synthesize_wav(text,w,syn_config=cfg)
        b.seek(0)
        with wave.open(b,"rb") as w:
            if w.getnchannels()!=1 or w.getsampwidth()!=2:raise RuntimeError("unsupported PCM")
            fs=w.getframerate();x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
        g=math.gcd(fs,SR); x=resample_poly(x,SR//g,fs//g)*gain
        if not len(x) or len(x)>SR*30 or not np.isfinite(x).all():raise RuntimeError("speech output bound")
        return x
    def render(self,draft,profiles,confirmed):
        if confirmed is not True:raise ValueError("original spoken dialogue confirmation required")
        validate(draft)
        if not 1<=len(draft["segments"])<=12 or sum(len(s["voices"]) for s in draft["segments"])>24:raise ValueError("bounded lines")
        ids={v["id"] for v in draft["voices"]}
        if set(profiles)!=ids:raise ValueError("explicit profile per voice")
        pins={}
        for id,p in profiles.items():
            if set(p)!={"stock","length_scale","variation","gain"}:raise ValueError("profile schema")
            for k,lo,hi in (("length_scale",.75,1.4),("variation",.3,.8),("gain",.2,1)):
                n=p[k]
                if type(n) not in (int,float) or not math.isfinite(n) or not lo<=n<=hi:raise ValueError("prosody bounds")
            pins[id]=self.pins(p["stock"])
        for s in draft["segments"]:
            if not s["text"].strip() or len(s["text"])>250 or s["end"]>90 or s["marks"]:raise ValueError("unsupported marks or bounded text/timeline; no silent omission")
        if draft["learn_intent"]:raise ValueError("learning not supported")
        guard()
        contract={"schema":1,"draft":draft,"profiles":profiles,"pins":pins,"engine":"piper-stock-cpu","speech_only":True}
        job=hashlib.sha256(canonical(contract)).hexdigest()
        dest=self.output/job
        with LOCK:
            if dest.exists():
                r=json.loads((dest/"receipt.json").read_bytes())
                expected={s["id"]+"-"+v+".wav" for s in draft["segments"] for v in s["voices"]}|{"speech-only.wav"}
                if dest.is_symlink() or r["contract"]!=contract or r["job"]!=job or set(r["files"])!=expected or any((dest/f).is_symlink() or digest(dest/f)!=sha for f,sha in r["files"].items()):raise RuntimeError("existing receipt mismatch")
                return {**r,"deduplicated":True}
            # Only build in an exclusive new job directory. No overwrite of originals.
            dest.mkdir()
            tracks=[]; files={};meta=[]
            def save(name,x):
                with (dest/name).open("xb") as f:
                    with wave.open(f,"wb") as w:
                        w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR)
                        w.writeframes(np.round(np.clip(x,-.999,.999)*32767).astype("<i2").tobytes())
                files[name]=digest(dest/name)
            try:
                for s in draft["segments"]:
                    for ident in s["voices"]:
                        p=profiles[ident]
                        x=self.speak(s["text"],p["stock"],p["length_scale"],p["variation"],p["gain"],pins[ident])
                        start=round(s["start"]*SR);end=start+len(x)
                        if end>SR*120:raise RuntimeError("actual timeline bound")
                        name=s["id"]+"-"+ident+".wav";save(name,x)
                        tracks.append((start,x))
                        meta.append({"id":s["id"],"voice":ident,"text_sha":hashlib.sha256(s["text"].encode("utf8")).hexdigest(),"file":name,"start_frame":start,"end_frame":end,"duration_s":len(x)/SR,"planned_end_s":s["end"],"overrun_s":max(0,end/SR-s["end"])})
                mix=np.zeros(max(m["end_frame"] for m in meta),np.float32)
                for st,x in tracks:mix[st:st+len(x)]+=x
                peak=float(np.max(np.abs(mix)));gain=min(1,.95/max(peak,1e-9));save("speech-only.wav",mix*gain)
                overlaps=[{"a":a["file"],"b":b["file"],"frames":min(a["end_frame"],b["end_frame"])-max(a["start_frame"],b["start_frame"])} for i,a in enumerate(meta) for b in meta[i+1:] if min(a["end_frame"],b["end_frame"])>max(a["start_frame"],b["start_frame"])]
                r={"job":job,"contract":contract,"lines":meta,"files":files,"overlaps":overlaps,"mix_gain":gain,"sample_rate":SR,"mix_frames":len(mix),"deduplicated":False}
                with (dest/"receipt.json").open("xb") as f:f.write(canonical(r))
                return r
            except Exception:
                # Partial output remains quarantined; no receipt, no reuse.
                raise
def register(app,engine):
    if os.getenv("ORFEU_HYBRID_SPEECH")!="1":return False
    from flask import request,jsonify
    @app.post("/api/hybrid-speech/render")
    def render():
        if request.remote_addr not in ("127.0.0.1","::1") or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if request.content_length is None or request.content_length>65536:return jsonify(error="size"),413
        try:
            obj=request.get_json()
            if set(obj)!={"draft","profiles","confirmed_original_dialogue"}:raise ValueError("schema")
            return jsonify(engine.render(obj["draft"],obj["profiles"],obj["confirmed_original_dialogue"]))
        except ValueError as e:return jsonify(error=str(e)),400
        except Exception:return jsonify(error="blocked: engine/resource/receipt"),503
    return True

