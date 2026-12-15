@echo off
cd /d "%~dp0"
if not exist .venv-memu\Scripts\python.exe (
  py -3.14 -m venv .venv-memu || exit /b 1
)
.venv-memu\Scripts\python.exe -c "import fastapi,uvicorn,PIL,multipart,qrcode,nanobot,memu" 2>nul || .venv-memu\Scripts\python.exe -m pip install -r requirements-web.txt || exit /b 1
if not exist web\node_modules\silk-wasm\lib\silk.wasm call npm --prefix web ci || exit /b 1
if not exist web\dist\index.html (
  call npm --prefix web run build || exit /b 1
)
.venv-memu\Scripts\python.exe -m couple.server
