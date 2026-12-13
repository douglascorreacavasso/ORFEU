@echo off
chcp 65001 >nul
title ORFEU - Instalador
call "%~dp0programa\INSTALAR.bat" %*
pause
