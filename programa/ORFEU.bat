@echo off
chcp 65001 >nul
title ORFEU
cd /d "%~dp0"

REM  detecta o arquivo principal (ORFEU.py ou desktop.py)
set "APP="
if exist "%~dp0ORFEU.py"   set "APP=%~dp0ORFEU.py"
if exist "%~dp0desktop.py" set "APP=%~dp0desktop.py"
if not defined APP (
    echo [ERRO] Nao achei ORFEU.py nem desktop.py. Rode o INSTALAR.bat primeiro.
    pause & exit /b 1
)

REM  usa o python do ambiente (nunca depende de associacao de .py do Windows)
set "PYW=%~dp0venv\Scripts\pythonw.exe"
set "PY=%~dp0venv\Scripts\python.exe"
if not exist "%PYW%" (
    echo Ambiente nao encontrado. Rode primeiro o INSTALAR.bat
    pause & exit /b 1
)

REM  inicia SEM console (pythonw). Se quiser ver erros, troque PYW por PY.
start "" "%PYW%" "%APP%"
exit /b 0
