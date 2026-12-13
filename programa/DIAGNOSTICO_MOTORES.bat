@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title ORFEU - Diagnostico de Motores (50 formas)
cd /d "%~dp0"

set "REL=%~dp0RELATORIO_MOTORES.txt"
set "PY=%~dp0venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo ================================================================
echo   ORFEU - DIAGNOSTICO PROFUNDO DE MOTORES
echo   Testa cada motor de 50 formas diferentes e gera relatorio
echo   Relatorio: RELATORIO_MOTORES.txt
echo ================================================================
echo.
echo Isso pode demorar BASTANTE (baixa e testa muita coisa).
echo Pode deixar rodando e ir fazer outra coisa.
echo.

REM  Delega toda a logica pesada pro Python (mais robusto que batch puro).
"%PY%" "%~dp0diagnostico_motores.py"

echo.
echo ================================================================
echo   CONCLUIDO! Abrindo o relatorio...
echo   Me mande o arquivo RELATORIO_MOTORES.txt
echo ================================================================
if exist "%REL%" start "" notepad "%REL%"
pause
exit /b 0
