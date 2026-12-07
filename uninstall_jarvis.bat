@echo off
cd /d "%~dp0"
set "PY=python"
%PY% -c "import sys" >nul 2>&1 || set "PY=py"
%PY% -c "import sys" >nul 2>&1 || goto nopython

powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*jarvis.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
%PY% jarvis.py --uninstall
pause
exit /b 0

:nopython
echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
pause
exit /b 1
