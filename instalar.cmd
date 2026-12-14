@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  Fantasy Advisor - Instalacion
echo ============================================
echo.

set "PYCMD="
py -3.11 --version >nul 2>&1 && set "PYCMD=py -3.11"
if not defined PYCMD py -3 --version >nul 2>&1 && set "PYCMD=py -3"
if not defined PYCMD python --version >nul 2>&1 && set "PYCMD=python"

if not defined PYCMD (
    echo ERROR: No encuentro Python. Instala Python 3.11 o posterior desde
    echo https://www.python.org/downloads/ y marca "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creando entorno virtual en .venv ...
    %PYCMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR: No se pudo crear el entorno virtual.
        echo.
        pause
        exit /b 1
    )
) else (
    echo El entorno virtual ya existe; se reutiliza.
)

echo Actualizando pip ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
    echo ERROR: No se pudo actualizar pip.
    echo.
    pause
    exit /b 1
)

echo Instalando Fantasy Advisor ...
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
    echo ERROR: No se pudo instalar el proyecto.
    echo.
    pause
    exit /b 1
)

echo.
echo Listo. A partir de ahora abre la app con: iniciar.cmd
echo.
pause
endlocal
