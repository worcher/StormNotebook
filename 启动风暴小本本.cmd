@echo off
setlocal
cd /d "%~dp0"
title Storm Notebook
if exist ".\program\portable.flag" cd /d ".\program"
set "entry=src\backend\launcher.py"
if exist ".\portable.flag" set "entry=launcher.py"

rem 1. Packaged runtime shipped with the release build
if exist ".\runtime\python.exe" (
    ".\runtime\python.exe" -E -B -X utf8 "%entry%" %*
    goto done
)

rem 2. Python 3.13 downloaded into .build by the release tooling
if exist ".\.build\python\python.exe" (
    ".\.build\python\python.exe" -E -B -X utf8 "%entry%" %*
    goto done
)

rem 3. System py launcher: 3.13 first, then any other installed version
where.exe py.exe >nul 2>nul
if not errorlevel 1 (
    for %%V in (3.13 3.12 3.14 3) do (
        if not defined SN_PY (
            py -%%V -c "import tkinter" >nul 2>nul
            if not errorlevel 1 set "SN_PY=py -%%V"
        )
    )
)

rem 4. python.exe on PATH
if not defined SN_PY (
    python.exe -c "import tkinter" >nul 2>nul
    if not errorlevel 1 set "SN_PY=python.exe"
)

if not defined SN_PY (
    echo No usable Python 3 runtime found. Please install Python 3.13 x64 and retry.
    pause
    exit /b 1
)

%SN_PY% -E -B -X utf8 "%entry%" %*

:done
if errorlevel 1 pause
