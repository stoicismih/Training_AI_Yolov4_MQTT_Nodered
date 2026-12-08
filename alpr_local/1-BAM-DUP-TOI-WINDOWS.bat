@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM Tim Python: thu lenh "python" truoc, roi den "py"
where python >nul 2>nul
if %errorlevel%==0 (
    python "CHAY-TAT-CA.py"
    goto end
)
where py >nul 2>nul
if %errorlevel%==0 (
    py "CHAY-TAT-CA.py"
    goto end
)

echo.
echo ============================================================
echo   KHONG TIM THAY PYTHON TREN MAY
echo ============================================================
echo.
echo   Cach sua (lam 1 lan):
echo     1. Vao https://www.python.org/downloads/
echo     2. Bam "Download Python" (ban moi nhat)
echo     3. Mo file vua tai. O man hinh dau tien, TICH VAO o
echo        "Add python.exe to PATH" o phia duoi cung
echo     4. Bam "Install Now", doi xong roi dong lai
echo     5. Quay lai day, bam dup lai file nay
echo.
start https://www.python.org/downloads/
pause

:end
