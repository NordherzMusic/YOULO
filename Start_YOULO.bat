@echo off
setlocal
chcp 65001 >nul
title YOULO - Sichere Beta
set "YOULO_HOME=C:\pinokio\api\YOULO"
cd /d "%YOULO_HOME%"
if not exist "%YOULO_HOME%\.venv\Scripts\python.exe" (
  echo FEHLER: Die lokale Python-Umgebung fehlt.
  echo Bitte im Projektordner ausfuehren:
  echo   python -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
if not exist "%YOULO_HOME%\logs" mkdir "%YOULO_HOME%\logs"
set "YOULO_OPEN_BROWSER=1"
echo ============================================================
echo   YOULO - Echte Menschen. Echte Community.
echo   Geschlossene Beta ab 18 Jahren
echo   Adresse: http://127.0.0.1:8800
echo   Beenden mit Strg+C
echo ============================================================
"%YOULO_HOME%\.venv\Scripts\python.exe" -u "%YOULO_HOME%\run.py"
if errorlevel 1 (
  echo.
  echo Der Server wurde mit einem Fehler beendet. Siehe Meldung oben.
  pause
)
endlocal
