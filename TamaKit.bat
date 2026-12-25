@echo off
rem Windows: double-click to open the TamaKit app (needs Python 3 from python.org)
cd /d "%~dp0"
py -3 -m tamakit app 2>nul || python -m tamakit app
if errorlevel 1 pause
