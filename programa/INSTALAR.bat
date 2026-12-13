@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title ORFEU - Instalador
cd /d "%~dp0"
set "LOG=%~dp0setup_log.txt"
echo ORFEU setup %date% %time% > "%LOG%"

echo ============================================================
echo   ORFEU - INSTALADOR ^(automatico - nao precisa fazer nada^)
echo   Se algo falhar, me mande o arquivo setup_log.txt
echo ============================================================
echo.

REM ==== detecta qual e o arquivo principal do ORFEU ====
set "APP="
if exist "%~dp0ORFEU.py"   set "APP=%~dp0ORFEU.py"
if exist "%~dp0desktop.py" set "APP=%~dp0desktop.py"
if not defined APP (
    echo [ERRO] Nao achei ORFEU.py nem desktop.py nesta pasta.
    echo [ERRO] arquivo principal ausente >> "%LOG%"
    pause & exit /b 1
)
echo   App principal: !APP!
echo   app=!APP! >> "%LOG%"

REM ==== 0) Python ====
where python >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Python nao encontrado. Instale em python.org marcando "Add to PATH" e rode de novo.
    echo [ERRO] python ausente >> "%LOG%"
    pause & exit /b 1
)
python --version >> "%LOG%" 2>&1

REM ==== 1) uv (gerencia Python 3.12) ====
echo [1/6] Preparando gerenciador...
set "UV=%USERPROFILE%\.local\bin\uv.exe"
if not exist "%UV%" where uv >nul 2>nul && set "UV=uv"
if not exist "%USERPROFILE%\.local\bin\uv.exe" if not "%UV%"=="uv" (
    powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex" >> "%LOG%" 2>&1
    set "UV=%USERPROFILE%\.local\bin\uv.exe"
)
echo   OK

REM ==== 2) Ambiente Python 3.12 (PyTorch nao existe p/ 3.13+) ====
echo [2/6] Preparando ambiente Python 3.12...
set REFAZER=0
if not exist "venv\Scripts\python.exe" set REFAZER=1
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -c "import sys;sys.exit(0 if sys.version_info[:2] in [(3,10),(3,11),(3,12)] else 1)" >nul 2>&1
    if errorlevel 1 ( rmdir /s /q venv >nul 2>&1 & set REFAZER=1 )
)
if "!REFAZER!"=="1" (
    echo   Baixando Python 3.12 ^(so na 1a vez, pode demorar^)...
    if exist "%UV%" "%UV%" python install 3.12 >> "%LOG%" 2>&1
    if exist "%UV%" "%UV%" venv --seed --python 3.12 venv >> "%LOG%" 2>&1
    if not exist "venv\Scripts\python.exe" py -3.12 -m venv venv >> "%LOG%" 2>&1
    if not exist "venv\Scripts\python.exe" python -m venv venv >> "%LOG%" 2>&1
)
if not exist "venv\Scripts\python.exe" (
    echo [ERRO] Nao consegui criar o ambiente. Veja setup_log.txt
    echo [ERRO] venv falhou >> "%LOG%"
    pause & exit /b 1
)
set "PY=%~dp0venv\Scripts\python.exe"
"%PY%" -m ensurepip --upgrade >> "%LOG%" 2>&1
for /f "tokens=2" %%v in ('"%PY%" --version 2^>^&1') do set PYVER=%%v
echo   OK - Python !PYVER!

REM ==== 3) Base do ORFEU (com feedback pra nao parecer travado) ====
echo [3/6] Instalando base ^(flask, audio, etc^)...
echo   ^> atualizando pip...
"%PY%" -m pip install --upgrade pip setuptools wheel >> "%LOG%" 2>&1
echo   ^> instalando flask e webview...
"%PY%" -m pip install flask pywebview >> "%LOG%" 2>&1
echo   ^> instalando audio ^(numpy, librosa, ffmpeg^) - pode demorar...
REM  numpy<2.3: numpy>=2.3 quebra o numba -> quebra XTTS/librosa ("Numba needs NumPy 2.4 or less")
"%PY%" -m pip install "numpy<2.3" psutil imageio-ffmpeg soundfile scikit-learn >> "%LOG%" 2>&1
"%PY%" -m pip install librosa >> "%LOG%" 2>&1
echo   ^> instalando voz base ^(piper^)...
"%PY%" -m pip install piper-tts >> "%LOG%" 2>&1
"%PY%" -c "import flask,numpy,librosa,psutil,webview" 2>>"%LOG%"
if errorlevel 1 (
    echo [ERRO] A base nao instalou completa. Veja setup_log.txt
    echo [ERRO] base incompleta >> "%LOG%"
    pause & exit /b 1
)
echo   OK - base pronta

REM ==== 4) PyTorch (clonagem de voz + stems) ====
echo [4/6] Instalando PyTorch ^(clonagem de voz e separacao de faixas^)...
where nvidia-smi >nul 2>nul
if not errorlevel 1 (
    echo   GPU NVIDIA detectada - versao CUDA ^(download grande, aguarde^)...
    "%PY%" -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124 >> "%LOG%" 2>&1
) else (
    echo   Sem GPU NVIDIA - versao CPU...
    "%PY%" -m pip install torch torchvision torchaudio >> "%LOG%" 2>&1
)
"%PY%" -c "import torch;print('  OK - PyTorch',torch.__version__,'CUDA:',torch.cuda.is_available())" 2>>"%LOG%" || echo   [AVISO] PyTorch nao instalou - da pra instalar depois na aba Motores IA

REM ==== 5) Motores de voz/stems (XTTS + Demucs) ====
echo [5/6] Instalando clonagem de voz ^(XTTS^) e Demucs...
"%PY%" -m pip install "transformers<4.50" coqui-tts demucs >> "%LOG%" 2>&1
"%PY%" -c "import TTS" 2>>"%LOG%" && echo   OK - XTTS pronto || echo   [AVISO] XTTS depois pela aba Motores IA
"%PY%" -c "import demucs" 2>>"%LOG%" && echo   OK - Demucs pronto || echo   [AVISO] Demucs depois pela aba Motores IA

REM ==== 6) Atalho + INICIA O PROGRAMA (sem depender de associacao .py) ====
echo [6/6] Finalizando...
set "PYW=%~dp0venv\Scripts\pythonw.exe"
if not exist "%PYW%" set "PYW=%PY%"
powershell -NoProfile -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\ORFEU Estudio.lnk');$s.TargetPath='%~dp0ORFEU.bat';$s.WorkingDirectory='%~dp0';$s.IconLocation='%SystemRoot%\System32\shell32.dll,165';$s.Save()" >> "%LOG%" 2>&1

echo.
echo ============================================================
echo   CONCLUIDO! Abrindo o ORFEU...
echo   ^(Atalho "ORFEU Estudio" criado na area de trabalho^)
echo ============================================================
REM  IMPORTANTE: chama o Python EXPLICITAMENTE no arquivo.
REM  NUNCA usa "start ARQUIVO.py" (isso abriria no Bloco de Notas).
start "" "%PYW%" "!APP!"
timeout /t 3 >nul
exit /b 0
