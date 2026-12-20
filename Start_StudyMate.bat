@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_CMD=python"
python -c "import sys" >nul 2>&1
if errorlevel 1 set "PYTHON_CMD=py -3"
%PYTHON_CMD% -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.12 and enable Python on PATH, then reopen this launcher.
  pause
  exit /b 1
)
%PYTHON_CMD% check_setup.py
if errorlevel 1 (
  echo Installing missing packages. This step needs internet access.
  %PYTHON_CMD% -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Could not install dependencies. Check your internet connection and Python installation.
    pause
    exit /b 1
  )
)
%PYTHON_CMD% -m streamlit run app.py
pause
