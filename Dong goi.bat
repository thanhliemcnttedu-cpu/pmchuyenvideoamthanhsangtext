@echo off
rem Dong goi phan mem va tao bo cai dat setup\AI-Transcribe-Desktop-<phien ban>-setup.exe
cd /d "%~dp0"
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
".venv\Scripts\python.exe" tools\make_icons.py || goto :error
".venv\Scripts\python.exe" tools\make_installer_art.py || goto :error
".venv\Scripts\python.exe" -m PyInstaller --noconfirm AITranscribe.spec || goto :error
if not exist "%ISCC%" (
    echo Chua cai Inno Setup 6, bo qua buoc tao setup.exe.
    goto :done
)
if not exist "%LOCALAPPDATA%\AITranscribe\models\large-v3-turbo\.complete" (
    echo Chua co mo hinh Turbo. Dang tai khoang 1,6 GB...
    ".venv\Scripts\python.exe" -c "from aitranscribe import engine; engine.download_model('large-v3-turbo')" || goto :error
)
for /f %%v in ('.venv\Scripts\python.exe -c "import aitranscribe; print(aitranscribe.__version__)"') do set "VERSION=%%v"
"%ISCC%" /Qp /DAppVersion=%VERSION% installer\AITranscribe.iss || goto :error
:done
echo.
echo Xong. Ban chay thu: dist\AI Transcribe Desktop   Bo cai dat: setup\
if not "%1"=="nopause" pause
exit /b 0
:error
echo Dong goi that bai.
if not "%1"=="nopause" pause
exit /b 1
