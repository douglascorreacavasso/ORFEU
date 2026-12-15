#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/programa"
echo "[0%] Preparando ORFEU local (Linux/macOS, núcleo)"
if [[ ! -x venv/bin/python ]]; then
  if [[ -e venv ]]; then echo "Ambiente incompleto: renomeie apenas programa/venv."; exit 1; fi
  py=""
  for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,12)))'; then py="$candidate";break;fi
  done
  if [[ -z "$py" ]]; then echo "Instale Python 3.10–3.12 e execute novamente.";exit 1;fi
  "$py" -m venv venv
fi
venv/bin/python -c 'import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,12)))'
echo "[35%] Instalando núcleo"
venv/bin/python -m pip install -r requirements-core.txt
echo "[85%] Verificando"
venv/bin/python -m pip check
venv/bin/python smoke_install.py
echo "[100%] Núcleo validado. Motores neurais e dependências GUI são opcionais."
echo "Execute bash INICIAR_ORFEU.sh na raiz. Linux requer backend GTK/Qt do pywebview; macOS requer ambiente Cocoa compatível."
