@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  set "HUB_PYTHON=.venv\Scripts\python.exe"
) else (
  if exist "..\.venv\Scripts\python.exe" (
    set "HUB_PYTHON=..\.venv\Scripts\python.exe"
  ) else (
    echo First run: setting up the local Python 3.11 environment.
    where py >nul 2>&1
    if errorlevel 1 (
      python -m venv .venv
    ) else (
      py -3.11 -m venv .venv
    )
    if errorlevel 1 goto :failed
    set "HUB_PYTHON=.venv\Scripts\python.exe"
  )
)
"%HUB_PYTHON%" -c "import fastapi, uvicorn, dotenv, pydantic, langchain_core, langsmith, openai, pymupdf" >nul 2>&1
if errorlevel 1 (
  if not exist ".venv\Scripts\python.exe" goto :failed
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :failed
)
"%HUB_PYTHON%" -X utf8 serve.py --open
if errorlevel 1 goto :failed
exit /b 0
:failed
echo Setup failed. See README.md for Python 3.11 and dependency instructions.
pause
exit /b 1
