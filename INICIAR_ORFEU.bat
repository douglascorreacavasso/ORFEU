@echo off
chcp 65001 >nul
title ORFEU
cd /d "%~dp0programa"
if not exist "ORFEU.bat" (
  echo [ERRO] programa\ORFEU.bat nao encontrado.
  pause & exit /b 1
)
call "%~dp0programa\ORFEU.bat" %*
