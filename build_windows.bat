@echo off
REM Builds dist\StereonetStudio\StereonetStudio.exe
REM Needs Python 3.10+ from python.org (tick "Add python.exe to PATH" when installing).
cd /d "%~dp0"
python -m venv .venv || goto :error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || goto :error
pyinstaller --noconfirm StereonetStudio.spec || goto :error
echo.
echo Done: dist\StereonetStudio\StereonetStudio.exe
pause
exit /b 0
:error
echo Build failed.
pause
exit /b 1
