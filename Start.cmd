@echo off
cd /d "%~dp0"
python -X faulthandler studio.py 
if errorlevel 1 (
 echo LocalMind stopped. See LocalMind.log in this folder.
 pause
)
