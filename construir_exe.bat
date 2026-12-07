@echo off
chcp 65001 >nul
title Construir Guardian.exe
cls
echo.
echo  ====================================================
echo   Construyendo Guardian.exe
echo  ====================================================
echo.
echo  Esto se hace UNA SOLA VEZ y demora entre 3 y 10 minutos.
echo  No cierres esta ventana.
echo.

cd /d "%~dp0"

echo  [1/4] Verificando Python...
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
    python -c "import sys" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo.
    echo  ERROR: Python no esta instalado o no se agrego al PATH.
    echo  Descargalo de python.org y marca "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)
%PY% --version
echo.

echo  [2/4] Instalando lo necesario...
%PY% -m pip install --upgrade pip --quiet
%PY% -m pip install opencv-python pyinstaller --quiet
if errorlevel 1 (
    echo.
    echo  ERROR: fallo la instalacion. Revisa tu conexion a internet.
    echo.
    pause
    exit /b 1
)
echo  Listo.
echo.

echo  [3/4] Descargando el modelo de deteccion...
if exist "face_detection_yunet_2023mar.onnx" (
    echo  Ya estaba descargado.
) else (
    %PY% -c "import urllib.request; urllib.request.urlretrieve('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx','face_detection_yunet_2023mar.onnx')"
    if errorlevel 1 (
        echo.
        echo  ERROR: no se pudo descargar el modelo.
        echo.
        pause
        exit /b 1
    )
    echo  Descargado.
)
echo.

echo  [4/4] Empaquetando el ejecutable...
echo  (aqui es donde se demora, ten paciencia)
echo.
%PY% -m PyInstaller --noconfirm --onefile --windowed ^
    --name Guardian ^
    --icon guardian.ico ^
    --add-data "guardian.ico;." ^
    --add-data "face_detection_yunet_2023mar.onnx;." ^
    guardian_app.py

if errorlevel 1 (
    echo.
    echo  ERROR: fallo el empaquetado.
    echo.
    pause
    exit /b 1
)

set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
    echo  Creando el instalador...
    "%ISCC%" /Q instalador.iss
) else (
    echo  Inno Setup no esta instalado: no se creo el instalador.
)

echo.
echo  ====================================================
echo   LISTO
echo  ====================================================
echo.
echo  Tu programa quedo en:
echo     %cd%\dist\Guardian.exe
echo  Instalador para tu hermana:
echo     %cd%\salida\Instalar_Guardian.exe
echo.
echo  Ese archivo es portatil: puedes copiarlo a cualquier
echo  PC con Windows y funciona sin instalar nada.
echo.
pause
