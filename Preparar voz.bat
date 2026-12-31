@echo off
setlocal
title Lumbre - Voz
pushd "%~dp0" || exit /b 1
py -3.11 -I -B -X utf8 ".\voz\preparar.py"
set "salida=%errorlevel%"
if not "%salida%"=="0" echo Revisa el mensaje anterior. Se necesita Python 3.11 de 64 bits con py y pip.
popd
pause
exit /b %salida%
