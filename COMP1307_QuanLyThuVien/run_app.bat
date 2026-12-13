@echo off
setlocal
chcp 65001 >nul

echo ==================================================
echo   He thong Quan ly Thu vien - COMP1307 (FastAPI)
echo ==================================================

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)

echo Khoi dong may chu tai http://127.0.0.1:8000 ...
echo Nhan Ctrl+C de dung may chu.
echo.

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
endlocal
