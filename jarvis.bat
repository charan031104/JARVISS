@echo off
cd /d "%~dp0"
where pythonw >nul 2>&1 && (start "" pythonw jarvis.py) || (start "" pyw jarvis.py)
