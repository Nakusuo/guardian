# 🛡️ Guardian

**Tu pantalla, a salvo de miradas curiosas.** Guardian usa la webcam para detectar cuando alguien se asoma por encima de tu hombro y, en una fracción de segundo, trae al frente una ventana señuelo (tu Excel, tu Word, lo que quieras) para que nadie vea lo que estabas haciendo.

Todo ocurre **en tu PC**: no graba video, no guarda imágenes y no envía nada a internet.

## ⬇️ Descargar (siempre la última versión)

| | |
|---|---|
| **[Instalar_Guardian.exe](https://github.com/Nakusuo/guardian/releases/latest/download/Instalar_Guardian.exe)** | Instalador de un clic: icono, acceso directo y arranque con Windows. Actualiza una instalación previa. |
| **[Guardian.exe](https://github.com/Nakusuo/guardian/releases/latest/download/Guardian.exe)** | Versión portátil, sin instalar. |

> Windows SmartScreen puede avisar porque el programa no está firmado: *Más información → Ejecutar de todos modos*.

## ✨ Qué hace

- 👀 **Detecta una segunda cara** frente al monitor con YuNet (red neuronal ligera de OpenCV).
- 🚶 **Detecta a quien pasa por detrás**, aunque esté de espaldas o de perfil, mediante detección de movimiento que ignora al usuario y los cambios de luz.
- 🪄 **Cambia de ventana al instante**, incluso desde segundo plano (Windows bloquea `SetForegroundWindow`; Guardian lo esquiva).
- 🔬 **Vista de cámara para calibrar**: marca lo que ve el programa (tu cara en verde, intrusos en rojo).
- 🧠 **Se acuerda de tu configuración** y puede arrancar solo con Windows, minimizado.
- 📦 **Instalador de un clic**, sin necesidad de instalar Python.

## 🚀 Uso rápido

1. Abre Excel, Word o la ventana que usarás de tapadera.
2. Abre Guardian y elígela en la lista (↻ para refrescar).
3. Pulsa **Iniciar protección**.

## 🧰 Compilar el instalador

Requiere Windows y Python 3. Doble clic en `construir_exe.bat`. Genera:

- `dist\Guardian.exe`: ejecutable portátil.
- `salida\Instalar_Guardian.exe`: instalador con icono, acceso directo y opción de inicio automático (necesita [Inno Setup](https://jrsoftware.org/isinfo.php); si no está, solo se crea el `.exe`).

También puedes correrlo desde el código: `pip install opencv-python` y `python guardian_app.py`. Versión por consola: `python guardian.py --debug`.

## 📁 Archivos

| Archivo | Para qué sirve |
|---|---|
| `guardian_app.py` | Interfaz gráfica y lógica de vigilancia |
| `guardian.py` | Detector de caras y modo consola |
| `ventanas.py` | Listar y traer ventanas al frente (ctypes, sin dependencias) |
| `instalador.iss` | Receta del instalador (Inno Setup) |
| `construir_exe.bat` | Genera el `.exe` y el instalador |

## ⚠️ Límites honestos

- Si alguien se tapa la cara o está muy de perfil, no se detecta su cara.
- El detector de movimiento no distingue personas de otros objetos que se mueven (cortinas, puertas).
- Las notificaciones de Windows pueden aparecer igual.
- El `.exe` no está firmado: SmartScreen o el antivirus pueden avisar.
- Mientras vigila, la cámara está ocupada (Zoom/Teams/Meet no podrán usarla).

Hecho con Python, OpenCV y tkinter.
