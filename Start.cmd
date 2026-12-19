@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
 ".venv\Scripts\python.exe" -X faulthandler studio.py
) else (
 python -X faulthandler studio.py
)
if errorlevel 1 (
 echo LocalMind stopped. See LocalMind.log in this folder.
 pause
)
