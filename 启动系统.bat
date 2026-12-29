@echo off
cd /d "%~dp0"
set "PY=python"
if exist "E:\python313\python.exe" set "PY=E:\python313\python.exe"

echo ============================================
echo   Reading System Launcher (Django)
echo   http://127.0.0.1:8000/
echo ============================================
echo.

%PY% -c "import django" >nul 2>&1
if errorlevel 1 (
    echo [1/4] Django not found, installing dependencies...
    %PY% -m pip install -r requirements.txt
)

if not exist "db.sqlite3" (
    echo [2/4] Database not found, initializing demo data...
    %PY% manage.py migrate
    %PY% manage.py seed_demo --reset
    %PY% manage.py evaluate_recommend
)

echo [3/4] Starting server...
start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000/"

echo [4/4] Press Ctrl+C to stop.  Accounts: admin/admin123456, wangyong/123456, reader000/123456
%PY% manage.py runserver 127.0.0.1:8000

echo.
echo Server stopped.
pause
