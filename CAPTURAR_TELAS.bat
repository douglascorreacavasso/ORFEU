@echo off
setlocal
cd /d "%~dp0programa"
set "PY=python"
if exist "venv\Scripts\python.exe" set "PY=venv\Scripts\python.exe"
"%PY%" -m pip install playwright || goto erro
"%PY%" -m playwright install chromium || goto erro
echo Inicie o backend em uma segunda janela com:
echo   cd /d "%CD%"
echo   "%PY%" -c "from backend import app; app.run(host='127.0.0.1',port=7860,threaded=True)"
echo.
echo Quando o servidor estiver ativo, pressione uma tecla para capturar.
pause
"%PY%" capturar_telas.py http://127.0.0.1:7860 prints_reais || goto erro
echo Capturas em "%CD%\prints_reais"
pause
exit /b 0
:erro
echo Nao foi possivel concluir. Confira as mensagens acima.
pause
exit /b 1
