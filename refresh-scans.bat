@echo off
rem Runs the swing scans on this PC and saves them to the live site.
rem Double-click it, or run it with list names, e.g.  refresh-scans nifty50
cd /d "%~dp0backend"
python scripts\refresh_live_scans.py %*
set RESULT=%ERRORLEVEL%
echo.
if "%RESULT%"=="0" (echo Done. Refresh https://www.profitlife.in to see the results.) else (echo Not finished. See the message above.)
rem Keep the window open when started by double-click.
echo %CMDCMDLINE% | find /i "/c" >nul && if not defined NOPAUSE pause
exit /b %RESULT%
