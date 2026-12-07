@echo off
cd /d "%~dp0"
set "PY=python"
%PY% -c "import sys" >nul 2>&1 || set "PY=py"
%PY% -c "import sys" >nul 2>&1 || goto nopython

echo Stopping any running copy...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*jarvis.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

echo Installing packages...
%PY% -m pip install SpeechRecognition PyAudio pywin32 requests edge-tts psutil || goto failed

echo Setting up startup and shortcuts...
%PY% jarvis.py --install || goto failed

echo Starting Jarvis...
%PY% -c "import os, win32com.client as c; os.startfile(c.Dispatch('WScript.Shell').SpecialFolders('Desktop') + r'\Jarvis.lnk')" || goto failed

echo.
echo Done. Wait for "Jarvis is ready".
pause
exit /b 0

:failed
echo.
echo Setup failed. See the error above.
pause
exit /b 1

:nopython
echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
pause
exit /b 1
