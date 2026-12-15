@echo off
chcp 65001 >nul
title ORFEU - Instalador
call "%~dp0programa\INSTALAR.bat" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
