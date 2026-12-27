"""Local serial speech worker, used by a pinned external Python interpreter."""
import os,sys,json,pathlib
def main():
    import psutil
    p=psutil.Process();p.cpu_affinity(p.cpu_affinity()[:1]);p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.2)>=65:raise RuntimeError("resource guard")
    os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    from hybrid_speech import Engine
    if len(sys.argv)!=3:raise ValueError("worker contract")
    b=sys.stdin.buffer.read(65537)
    if len(b)>65536:raise ValueError("size")
    obj=json.loads(b)
    engine=Engine(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
    r=engine.render(obj["draft"],obj["profiles"],obj["confirmed_original_dialogue"])
    print(json.dumps({"ok":True,"receipt":r},ensure_ascii=False),flush=True)
if __name__=="__main__":
    try:main()
    except ValueError:print('{"ok":false,"reason":"contract"}',flush=True);sys.exit(2)
    except Exception:print('{"ok":false,"reason":"engine_resource_or_receipt"}',flush=True);sys.exit(3)
