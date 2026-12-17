@echo off
chcp 65001 >nul
setlocal DisableDelayedExpansion
title ORFEU - Instalador atualizado
cd /d "%~dp0"
set "LOG=%~dp0setup_log.txt"
set "BASE=0"
set "LAUNCH=1"
set "SHORTCUT=1"
set "WARN=0"
:args
if "%~1"=="" goto start
if /i "%~1"=="--base" set "BASE=1"
if /i "%~1"=="--no-launch" set "LAUNCH=0"
if /i "%~1"=="--no-shortcut" set "SHORTCUT=0"
shift
goto args
:start
echo ORFEU setup %date% %time% > "%LOG%"
echo [0%%] Verificando arquivos do programa...
for %%f in (desktop.py backend.py requirements-core.txt smoke_install.py arranjo.py warp_musical.py midi_studio.py sintetizador.py efeitos_arranjo.py loops_studio.py triagem_clonagem.py retentativas_clonagem.py smr_studio.py backup_local.py recuperacao_local.py portabilidade.py web\smr_studio.js web\loops_studio.js web\midi_studio.js web\orfeu.ico) do if not exist "%%f" (
  echo [ERRO] Arquivo ausente: %%f. Extraia o ZIP inteiro.
  echo Arquivo ausente: %%f >> "%LOG%"
  goto fail
)
set "PY=%~dp0venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" -c "import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,12)))" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo [ERRO] Ambiente anterior incompativel. Renomeie somente programa\venv e execute novamente.
    goto fail
  )
  goto deps
)
if exist "venv" (
  echo [ERRO] Ambiente incompleto. Renomeie somente programa\venv e execute novamente.
  goto fail
)
echo [15%%] Criando ambiente Python...
py -3.12 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  py -3.12 -m venv venv >> "%LOG%" 2>&1
  if not errorlevel 1 goto deps
  goto fail
)
python -c "import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,12)))" >nul 2>nul
if not errorlevel 1 (
  python -m venv venv >> "%LOG%" 2>&1
  if not errorlevel 1 goto deps
  goto fail
)
set "UV=%USERPROFILE%\.local\bin\uv.exe"
if exist "%UV%" goto uv_ready
where uv >nul 2>nul
if not errorlevel 1 (
  set "UV=uv"
  goto uv_ready
)
echo Baixando gerenciador uv oficial...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >> "%LOG%" 2>&1
if errorlevel 1 goto fail
if not exist "%UV%" (
  echo [ERRO] uv nao encontrado. Instale Python 3.12 ou uv e tente novamente.
  goto fail
)
:uv_ready
"%UV%" python install 3.12 >> "%LOG%" 2>&1
if errorlevel 1 goto fail
"%UV%" venv --seed --python 3.12 venv >> "%LOG%" 2>&1
if errorlevel 1 goto fail
:deps
if not exist "%PY%" goto fail
"%PY%" -c "import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,12)))" >> "%LOG%" 2>&1
if errorlevel 1 goto fail
echo [35%%] Instalando nucleo, MIDI e bibliotecas de audio...
"%PY%" -m pip --version >> "%LOG%" 2>&1
if errorlevel 1 "%PY%" -m ensurepip --upgrade >> "%LOG%" 2>&1
"%PY%" -m pip install -r requirements-core.txt >> "%LOG%" 2>&1
if errorlevel 1 goto fail
if "%BASE%"=="1" goto check
echo [50%%] Verificando PyTorch...
"%PY%" -c "import torch,torchaudio,torchvision" >> "%LOG%" 2>&1
if not errorlevel 1 goto engines
where nvidia-smi >nul 2>nul
if not errorlevel 1 (
  "%PY%" -m pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124 >> "%LOG%" 2>&1
) else (
  "%PY%" -m pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu >> "%LOG%" 2>&1
)
"%PY%" -c "import torch,torchaudio,torchvision;print('CUDA:',torch.cuda.is_available())" >> "%LOG%" 2>&1
if errorlevel 1 set "WARN=1"
:engines
echo [65%%] Instalando voz, separacao e transcricao...
"%PY%" -m pip install -r requirements-core.txt "transformers<4.50" "coqui-tts==0.26.2" demucs piper-tts faster-whisper >> "%LOG%" 2>&1
if errorlevel 1 set "WARN=1"
"%PY%" -c "import torch,torchaudio;from TTS.api import TTS;import demucs.separate,piper,faster_whisper" >> "%LOG%" 2>&1
if errorlevel 1 set "WARN=1"
:check
echo [85%%] Verificando dependencias, FFmpeg, backend e MIDI...
"%PY%" -m pip check >> "%LOG%" 2>&1
if errorlevel 1 goto fail
"%PY%" smoke_install.py >> "%LOG%" 2>&1
if errorlevel 1 goto fail
if "%SHORTCUT%"=="1" (
  echo [95%%] Criando atalho...
  set "ORFEU_DIR=%~dp0"
  powershell -NoProfile -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'ORFEU Estudio.lnk'));$s.TargetPath=(Join-Path $env:ORFEU_DIR 'ORFEU.bat');$s.WorkingDirectory=$env:ORFEU_DIR;$s.IconLocation=(Join-Path $env:ORFEU_DIR 'web\orfeu.ico')+',0';$s.Save()" >> "%LOG%" 2>&1
  if errorlevel 1 set "WARN=1"
)
echo [100%%] Nucleo validado.
if "%BASE%"=="1" echo Modo base: motores neurais nao instalados por esta execucao.
echo Pesos, ACE-Step e WebView2 nativo requerem verificacao no computador.
if "%WARN%"=="1" (
  echo [AVISO] Instalacao parcial: confira setup_log.txt e Motores IA.
  if "%LAUNCH%"=="1" call "%~dp0ORFEU.bat"
  exit /b 2
)
if "%LAUNCH%"=="1" (
  call "%~dp0ORFEU.bat"
  if errorlevel 1 exit /b 2
)
exit /b 0
:fail
echo [ERRO] Instalacao nao validada. Consulte "%LOG%"
exit /b 1
