@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Cai lai thu vien (thu cong)

echo ============================================================
echo   CAI LAI THU VIEN - dung khi file 1-BAM-DUP bao loi
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo   Chua co moi truong .venv. Hay chay file 1-BAM-DUP-TOI-WINDOWS.bat truoc.
    echo.
    pause
    exit /b
)

echo   Dang cai thu vien... (2-5 phut, dung dong cua so nay)
echo.
".venv\Scripts\python.exe" -m pip install --prefer-binary -r requirements.txt

echo.
echo ============================================================
echo   Xong. Neu khong thay chu mau do o tren la OK.
echo   Bay gio bam dup file 1-BAM-DUP-TOI-WINDOWS.bat de chay.
echo ============================================================
pause
