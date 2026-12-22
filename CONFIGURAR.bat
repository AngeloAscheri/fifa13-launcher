@echo off
chcp 65001 >nul
rem FIFA 13 Historicos: instala el launcher en Windows (una sola vez). Opcional: CONFIGURAR.bat "D:\ruta\a\Game"
if not exist "%~dp0python\python.exe" (
  echo Extrae el zip entero antes de abrir este archivo.
  pause & exit /b 1
)
if "%~1"=="" (
  "%~dp0python\python.exe" -X utf8 "%~dp0motor.py" configurar-windows
) else (
  "%~dp0python\python.exe" -X utf8 "%~dp0motor.py" configurar-windows "%~1"
)
echo.
pause
