@echo off
setlocal
title Lumbre
pushd "%~dp0" || exit /b 1
set "opciones="
if /I "%~1"=="--check" set "opciones=-Comprobar"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File ".\preparar.ps1" %opciones%
set "salida=%errorlevel%"
popd
if not "%salida%"=="0" if not defined opciones pause
exit /b %salida%
