@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PY_EXE="
if exist "C:\ProgramData\anaconda3\python.exe" set "PY_EXE=C:\ProgramData\anaconda3\python.exe"
if not defined PY_EXE (
  for %%I in (python.exe) do if not "%%~$PATH:I"=="" set "PY_EXE=%%~$PATH:I"
)

if not defined PY_EXE (
  echo Python not found. Please install Python or Anaconda.
  pause
  exit /b 1
)

echo Starting Hong Kong Field Flora (http://localhost:8765/) ...
"%PY_EXE%" scripts\serve.py %*
pause
