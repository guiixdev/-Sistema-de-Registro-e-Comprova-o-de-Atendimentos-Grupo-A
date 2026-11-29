@echo off
rem SIRCA - demonstracao da banca. No Windows: dois cliques neste arquivo.
chcp 65001 >nul
title SIRCA - Demonstracao da banca
mode con: cols=132 lines=42
cd /d "%~dp0.."
if not exist demo\motor\node_modules (
  where npm >nul 2>nul
  if not errorlevel 1 (
    echo Primeira vez neste computador: instalando o PostgreSQL embutido ^(npm install^)...
    pushd demo\motor
    call npm install --silent --no-audit --no-fund
    popd
  )
)
set PYTHONUTF8=1
where py >nul 2>nul
if not errorlevel 1 (
  py -3 demo\demo_banca.py %*
) else (
  python demo\demo_banca.py %*
)
echo.
pause
