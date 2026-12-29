"""Um processo só para todos os trechos: abre uma vez, carrega o modelo uma vez e usa a placa de vídeo quando ela tem folga.

Recebe pela entrada padrão o caminho de cada pedido, um por linha, e responde uma linha JSON por pedido.
Fecha sozinho quando o Orfeu fecha (fim da entrada) ou depois de OCIOSO segundos sem pedido, para devolver a memória.
O contrato de cada pedido e o recibo são os mesmos do separation_worker.py, que continua como reserva.
"""
import sys,os,json,pathlib,importlib.metadata,threading,queue,shutil,traceback
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
OCIOSO=45
LIVRE_NA_PLACA=int(2.5*2**30)
def ler_pedido(job):
    req=json.loads((job/"request.json").read_bytes())
    if set(req)!={"schema","id","source_id","source_root","source_path","source_sha256","operation","confirmed"} or req["schema"]!=1 or req["confirmed"] is not True or req["id"]!=job.name or req["operation"] not in ("vad","demucs"):raise ValueError("job contract")
    return req
def escolher(torch):
    """Placa de vídeo só se existir e tiver memória livre: o motor de música também usa a placa."""
    try:
        if torch.cuda.is_available() and torch.cuda.mem_get_info()[0]>=LIVRE_NA_PLACA:return "cuda"
    except Exception:pass
    return "cpu"
class Servidor:
    def __init__(self,versoes):
        self.versoes=versoes;self.modelo={}
    def separar(self,job,req,device):
        from hybrid_dsp_registry import SourceRegistry,Router,Service
        from hybrid_separation import Service as Sep
        reg=SourceRegistry(req["source_root"]);reg.register(req["source_id"],req["source_path"],req["source_sha256"],True)
        s=Sep(Service(reg,job/"result",Router({})),pathlib.Path.home()/".cache/torch/hub/checkpoints/5c90dfd2-34c22ccb.th",
              pathlib.Path(sys.prefix)/"Lib/site-packages/faster_whisper/assets/silero_vad_v6.onnx",device)
        s.model=self.modelo.get(device)
        if not s.status()["demucs_local" if req["operation"]=="demucs" else "vad_local"]:raise RuntimeError("checkpoint missing")
        r=s.run(req["source_id"],req["operation"],True)
        if s.model is not None:self.modelo={device:s.model}
        return r
    def atender(self,job):
        from hybrid_dsp_registry import canon
        req=ler_pedido(job);device="cpu"
        if req["operation"]=="demucs":
            import torch
            device=escolher(torch)
        try:r=self.separar(job,req,device)
        except Exception as e:
            if device!="cuda" or "cuda" not in (type(e).__name__+str(e)).lower() and "out of memory" not in str(e).lower():raise
            # A placa falhou neste trecho: refaz no processador. A pasta parcial é deste mesmo pedido.
            self.modelo={};torch.cuda.empty_cache();shutil.rmtree(job/"result",ignore_errors=True)
            device="cpu";r=self.separar(job,req,device)
        with (job/"worker-result.json").open("xb") as f:f.write(canon({"schema":1,"job":req["id"],"runtime_versions":self.versoes,"result":r,"worker_pid":os.getpid(),"actual_device":device}))
def servir(entrada,responder,atender,ocioso=OCIOSO,limite=lambda op:165 if op=="demucs" else 75):
    fila=queue.Queue()
    def ler():
        for linha in entrada:fila.put(linha.strip())
        fila.put(None)
    threading.Thread(target=ler,daemon=True).start()
    while True:
        try:linha=fila.get(timeout=ocioso)
        except queue.Empty:return
        if linha is None:return
        if not linha:continue
        job=pathlib.Path(linha).resolve(strict=True)
        vigia=threading.Timer(limite(ler_pedido(job)["operation"]),lambda:os._exit(124));vigia.daemon=True;vigia.start()
        rc=0
        with (job/"worker.log").open("x",encoding="utf8") as log:
            try:atender(job)
            except Exception:rc=1;log.write(traceback.format_exc())
        vigia.cancel();responder({"job":job.name,"rc":rc})
def main():
    from separation_worker import VERSIONS
    saida=os.fdopen(os.dup(1),"w",encoding="utf8",buffering=1);os.dup2(2,1)      # nada além das respostas sai por aqui
    if sys.version_info[:3]!=(3,12,13) or any(importlib.metadata.version(k)!=v for k,v in VERSIONS.items()):raise RuntimeError("runtime version drift")
    import psutil
    p=psutil.Process();p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS);p.cpu_affinity(p.cpu_affinity()[:8:2] or p.cpu_affinity())
    import torch
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    responder=lambda x:saida.write(json.dumps(x)+"\n")
    responder({"pronto":True,"pid":os.getpid()})
    servir(sys.stdin,responder,Servidor(VERSIONS).atender)
if __name__=="__main__":main()
