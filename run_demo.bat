@echo off
setlocal EnableExtensions DisableDelayedExpansion
echo Starting AI CloudOps Incident Assistant...
pushd "%~dp0" || goto :folder_error

if not exist ".venv\Scripts\python.exe" goto :missing_python
set "PYTHONUTF8=1"
".venv\Scripts\python.exe" -u "startup_check.py"
if errorlevel 1 goto :failed

echo Checking local Ollama and the installed model...
".venv\Scripts\python.exe" -u "launch_demo.py"
if errorlevel 1 goto :failed
popd
exit /b 0

:missing_python
echo Windows virtual environment missing. Open PowerShell in this folder and run:
echo   py -3.11 -m venv .venv
echo   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
:failed
echo See the Windows setup section of README.md for help.
popd
pause
exit /b 1

:folder_error
echo Cannot open the project directory. Extract the project to a local folder first.
pause
exit /b 1
