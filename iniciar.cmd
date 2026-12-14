@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo No encuentro el entorno virtual; ejecuto la instalacion una vez.
    echo.
    call "%~dp0instalar.cmd"
    if errorlevel 1 (
        echo ERROR: La instalacion no termino correctamente.
        echo.
        pause
        exit /b 1
    )
)

echo Abriendo Fantasy Advisor en http://127.0.0.1:8765 ...
echo Cierra esta ventana o pulsa Ctrl+C para detener la aplicacion.
echo.

".venv\Scripts\python.exe" -m fantasy_advisor web %*
if errorlevel 1 (
    echo.
    echo La aplicacion se cerro con un error. Revisa el mensaje anterior.
    echo.
    pause
)

endlocal
