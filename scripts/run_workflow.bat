@echo off
chcp 65001 >nul
echo =====================================================================
echo  AI-DRIVEN SOFTWARE PROJECT MANAGEMENT - PORTABLE AGENT RUNNER (CLI)
echo =====================================================================
echo.

set SCRIPT_DIR=%~dp0
set ROOT_DIR=%SCRIPT_DIR%..
set PYTHON_EXE=%ROOT_DIR%\.venv\Scripts\python.exe

if not exist "%PYTHON_EXE%" (
    set PYTHON_EXE=python
)

echo [1/3] Kiem tra moi truong Python...
"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Khong tim thay Python! Vui long cai dat Python hoac tao .venv.
    pause
    exit /b 1
)

echo.
echo =====================================================================
echo  Chon che do thuc thi Agent Workflow:
echo   1. Chay Interactive Workflow (PO, Scrum Master, Tech Lead Council)
echo   2. Chay va xuat bao cao Markdown (.md)
echo   3. Chay va xuat Standalone Interactive Dashboard (.html)
echo   4. Chay va xuat day du (Markdown + Interactive HTML Dashboard)
echo =====================================================================
set /p CHOICE="Nhap lua chon cua ban (1-4, mac dinh 4): "

if "%CHOICE%"=="" set CHOICE=4

set TIMESTAMP=%date:~10,4%%date:~4,2%%date:~7,2%_%time:~0,2%%time:~3,2%%time:~6,2%
set TIMESTAMP=%TIMESTAMP: =0%

if "%CHOICE%"=="1" (
    echo [EXEC] Khoi chay Agent Interactive Workflow...
    "%PYTHON_EXE%" "%SCRIPT_DIR%portable_agent_workflow.py"
) else if "%CHOICE%"=="2" (
    echo [EXEC] Xuat bao cao Markdown...
    "%PYTHON_EXE%" "%SCRIPT_DIR%portable_agent_workflow.py" --export "workflow_report_%TIMESTAMP%.md"
) else if "%CHOICE%"=="3" (
    echo [EXEC] Xuat Interactive HTML Dashboard...
    "%PYTHON_EXE%" "%SCRIPT_DIR%portable_agent_workflow.py" --html "workflow_dashboard_%TIMESTAMP%.html"
) else (
    echo [EXEC] Xuat ca Markdown va Interactive HTML Dashboard...
    "%PYTHON_EXE%" "%SCRIPT_DIR%portable_agent_workflow.py" --export "workflow_report_%TIMESTAMP%.md" --html "workflow_dashboard_%TIMESTAMP%.html"
)

echo.
echo =====================================================================
echo  Hoan tat workflow! Nhan phim bat ky de thoat.
echo =====================================================================
pause >nul
