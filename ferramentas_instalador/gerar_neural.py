"""Gerar o Inno específico do piloto, sem tarefa automática ou bootstrap externo."""
import argparse
from pathlib import Path
import re
import gerar_iss as base

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--payload",required=True); ap.add_argument("--saida",required=True)
    ap.add_argument("--iss",required=True); ap.add_argument("--qa",action="store_true")
    ap.add_argument("--versao")
    a=ap.parse_args()
    root=Path(__file__).resolve().parents[1]
    p=base.gerar(root,a.payload,"douglascorreacavasso/ORFEU",a.saida,a.iss,a.versao)
    s=p.read_text("utf-8-sig")
    # Remove updater/task from experimental package. Manual upgrades only, with
    # original version guard. Do not download or change shared system components.
    s="\n".join(line for line in s.splitlines() if "autoatualizar" not in line
                  and "_atualizador" not in line
                  and line not in ("[UninstallRun]","[UninstallDelete]"))
    s=s.replace("CloseApplications=yes","CloseApplications=no").replace("Compression=lzma2/max","Compression=lzma2/fast")
    new="function PrepareToInstall(var NeedsRestart: Boolean): String;\nbegin\n  Result := '';\nend;\n"
    s,n=re.subn(r"function PrepareToInstall\(var NeedsRestart: Boolean\): String;\n.*?(?=\nprocedure InitializeWizard\(\);)",lambda _:new,s,count=1,flags=re.S)
    if n!=1 or "DownloadTemporaryFile" in s or "ExecutionPolicy" in s:raise RuntimeError("Modelo do instalador mudou")
    if a.qa:
        s=s.replace("douglas.orfeu.studio.neural.candidato","douglas.orfeu.studio.neural.qa")
        s=s.replace("ORFEU Studio Neural Candidato","ORFEU Studio Neural QA")
    old=re.search(r"^OutputBaseFilename=(.*)$",s,re.M).group(1)
    v=a.versao or "1.0.17"
    s=s.replace("OutputBaseFilename="+old,"OutputBaseFilename=ORFEU-Neural-"+("QA-" if a.qa else "")+v+"-Windows-x64")
    p.write_text(s+"\n","utf-8-sig",newline="\r\n")
if __name__=="__main__":main()
