"""External ORFEU worker. Only fixed job schema, source authorized by parent token manifest."""
import sys,os,json,pathlib,hashlib,importlib.metadata,time,threading
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hybrid_dsp_registry import SourceRegistry,Router,Service,sha,canon
from hybrid_separation import Service as Sep,DEM_SHA,VAD_SHA
VERSIONS={"torch":"2.6.0+cu124","demucs":"4.1.0","faster-whisper":"1.2.1","onnxruntime":"1.28.0","numpy":"2.2.6","scipy":"1.18.0","soundfile":"0.14.0","psutil":"7.2.2"}
def main():
    if len(sys.argv)!=2:raise ValueError("job only")
    job=pathlib.Path(sys.argv[1]).resolve(strict=True)
    req=json.loads((job/"request.json").read_bytes())
    if set(req)!={"schema","id","source_id","source_root","source_path","source_sha256","operation","confirmed"} or req["schema"]!=1 or req["confirmed"] is not True or req["id"]!=job.name or req["operation"] not in ("vad","demucs"):raise ValueError("job contract")
    watchdog=threading.Timer(165 if req["operation"]=="demucs" else 75,lambda:os._exit(124));watchdog.daemon=True;watchdog.start()
    if sys.version_info[:3]!=(3,12,13) or any(importlib.metadata.version(k)!=v for k,v in VERSIONS.items()):raise RuntimeError("runtime version drift")
    import psutil
    p=psutil.Process();p.cpu_affinity(p.cpu_affinity()[:1]);p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    if psutil.cpu_percent(.2)>=65 or psutil.virtual_memory().available<8*2**30:raise RuntimeError("resource guard")
    if req["operation"]=="demucs":
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
    reg=SourceRegistry(req["source_root"]);reg.register(req["source_id"],req["source_path"],req["source_sha256"],True)
    base=Service(reg,job/"result",Router({}))
    dem=pathlib.Path.home()/".cache/torch/hub/checkpoints/5c90dfd2-34c22ccb.th"
    vad=pathlib.Path(sys.prefix)/"Lib/site-packages/faster_whisper/assets/silero_vad_v6.onnx"
    s=Sep(base,dem,vad)
    if not s.status()["demucs_local" if req["operation"]=="demucs" else "vad_local"]:raise RuntimeError("checkpoint missing")
    result=s.run(req["source_id"],req["operation"],True)
    with (job/"worker-result.json").open("xb") as f:f.write(canon({"schema":1,"job":req["id"],"runtime_versions":VERSIONS,"result":result,"worker_pid":os.getpid(),"actual_device":"cpu"}))
if __name__=="__main__":main()


