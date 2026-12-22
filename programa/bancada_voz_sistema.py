"""Starts a loopback-only source candidate on a port separate from installed ORFEU."""
import argparse
import os
import sys
from pathlib import Path

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=7862)
    args=p.parse_args()
    if not 1024<=args.port<=65535 or args.port==7860:
        p.error("Use uma porta de bancada diferente da porta estável 7860.")
    os.environ.pop("ORFEU_DATA_DIR",None)
    os.chdir(Path(__file__).resolve().parent)
    from backend import app
    print(f"Vozes PT-BR: http://127.0.0.1:{args.port}/web/voz_sistema.html",flush=True)
    app.run(host="127.0.0.1",port=args.port,debug=False,use_reloader=False)
