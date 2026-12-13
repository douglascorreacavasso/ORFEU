@echo off
chcp 65001 >nul
title ORFEU - Diagnostico
call "%~dp0programa\DIAGNOSTICO_MOTORES.bat" %*
pause
