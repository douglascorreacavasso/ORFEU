#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/programa"
if [[ ! -x venv/bin/python ]]; then echo "Execute bash INSTALAR_ORFEU.sh primeiro.";exit 1;fi
exec venv/bin/python desktop.py
