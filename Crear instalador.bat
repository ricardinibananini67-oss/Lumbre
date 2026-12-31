@echo off
setlocal
title Lumbre - Crear instalador
pushd "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File ".\instalador\crear.ps1"
set "estado=%errorlevel%"
if not "%estado%"=="0" echo No se genero el instalador. Revisa los avisos anteriores.
popd
if /I not "%~1"=="--check" pause
exit /b %estado%
