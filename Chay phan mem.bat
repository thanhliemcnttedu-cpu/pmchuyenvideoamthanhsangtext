@echo off
rem Chay AI Transcribe Desktop tu ma nguon. Lan dau se tu tao moi truong va cai thu vien.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Dang cai dat lan dau, vui long doi...
    python -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0
:error
echo Cai dat that bai. Hay kiem tra Python 3.10 tro len va ket noi Internet.
pause
exit /b 1
