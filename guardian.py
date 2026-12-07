"""
Guardian - Detector de mirones por webcam
==========================================
Cuando la webcam detecta una segunda cara frente al monitor, trae al frente
una ventana senuelo que ya tienes abierta (Excel, Word, lo que definas).

Todo el procesamiento es local y en memoria: no graba video, no guarda
imagenes y no envia nada a ningun servidor.

INSTALACION
-----------
    pip install opencv-python

USO
---
    python guardian.py --listar                 ver los titulos de tus ventanas
    python guardian.py --debug                  calibrar viendo la camara
    python guardian.py                          modo normal (senuelo)
    python guardian.py --senuelo "Excel,Word"   prioridad de ventanas senuelo
    python guardian.py --accion cortina         pantalla negra en vez de senuelo
    python guardian.py --accion lock            bloquear la sesion de Windows

Salir: Ctrl+C en la consola (o la tecla q sobre la ventana de debug).

CALIBRACION
-----------
Corre primero con --debug y mira los recuadros. Si no detecta caras lejanas,
baja CONFIANZA o sube la resolucion. Si marca mirones donde no hay nadie
(un poster, un reflejo), sube CONFIANZA o sube AREA_MINIMA.
"""

import argparse
import ctypes
import os
import sys
import threading
import time
import urllib.request

import cv2

import ventanas

# ----------------------------------------------------------------- AJUSTES

CONFIANZA = 0.5            # umbral de deteccion (0-1). Mas alto = menos falsos positivos
AREA_MINIMA = 0.0006       # ignora caras mas chicas que esto (fraccion del cuadro)
FRAMES_PARA_ALERTA = 5     # frames seguidos con intruso antes de reaccionar
FRAMES_PARA_LIMPIAR = 20   # frames seguidos sin intruso antes de considerar despejado
ESPERA_ENTRE_CAMBIOS = 3.0 # segundos minimos entre dos cambios de ventana
FPS_OBJETIVO = 10          # suficiente para esto y deja la CPU tranquila
ANCHO, ALTO = 640, 480

SENUELOS_POR_DEFECTO = ["Excel", "Word", "PowerPoint", "Visual Studio Code",
                        "Bloc de notas", "Notepad"]

def ruta_recurso(nombre):
    """Ubica un archivo tanto al correr como .py como empaquetado en un .exe."""
    base = getattr(sys, "_MEIPASS", None)  # PyInstaller descomprime aqui
    if base:
        candidato = os.path.join(base, nombre)
        if os.path.exists(candidato):
            return candidato
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, nombre)


MODELO = "face_detection_yunet_2023mar.onnx"
MODELO_URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
              "models/face_detection_yunet/face_detection_yunet_2023mar.onnx")


# ---------------------------------------------------------------- DETECTOR

class DetectorCaras:
    """YuNet (DNN) si esta disponible; si no, cascada Haar de OpenCV."""

    def __init__(self, ancho, alto):
        self.ancho, self.alto = ancho, alto
        self.motor = None
        self.tipo = None

        ruta = ruta_recurso(MODELO)
        if not os.path.exists(ruta):
            ruta = self._descargar(ruta)

        if ruta and os.path.exists(ruta):
            try:
                self.motor = cv2.FaceDetectorYN.create(
                    ruta, "", (ancho, alto), CONFIANZA, 0.3, 5000)
                self.tipo = "yunet"
                print("[i] Detector: YuNet (preciso)")
                return
            except Exception as e:
                print(f"[!] No pude cargar YuNet ({e}). Uso Haar.")

        cascada = os.path.join(cv2.data.haarcascades,
                               "haarcascade_frontalface_default.xml")
        self.motor = cv2.CascadeClassifier(cascada)
        if self.motor.empty():
            raise RuntimeError(
                "No hay detector disponible. Reinstala con:\n"
                "    pip install --force-reinstall opencv-python")
        self.tipo = "haar"
        print("[i] Detector: Haar (basico)")

    @staticmethod
    def _misma(a, b):
        """True si dos cajas son la misma cara (el centro de una cae dentro de la otra)."""
        ax, ay = a[0] + a[2] / 2, a[1] + a[3] / 2
        bx, by = b[0] + b[2] / 2, b[1] + b[3] / 2
        return (b[0] <= ax <= b[0] + b[2] and b[1] <= ay <= b[1] + b[3]) or \
               (a[0] <= bx <= a[0] + a[2] and a[1] <= by <= a[1] + a[3])

    @staticmethod
    def _descargar(destino):
        print("[i] Descargando el modelo de deteccion (una sola vez, ~230 KB)...")
        try:
            urllib.request.urlretrieve(MODELO_URL, destino)
            if os.path.getsize(destino) > 50_000:
                print("[i] Modelo descargado.")
                return destino
            os.remove(destino)
        except Exception as e:
            print(f"[!] No se pudo descargar el modelo ({e}).")
        return None

    def detectar(self, frame):
        """Lista de cajas (x, y, w, h) ordenadas de mayor a menor area."""
        alto, ancho = frame.shape[:2]
        cajas = []

        if self.tipo == "yunet":
            if (ancho, alto) != (self.ancho, self.alto):
                self.ancho, self.alto = ancho, alto
                self.motor.setInputSize((ancho, alto))
            _, caras = self.motor.detect(frame)
            if caras is not None:
                cajas = [tuple(int(v) for v in c[:4]) for c in caras]
            # camaras oscuras: segunda pasada con la imagen aclarada (CLAHE)
            if len(cajas) < 2:
                lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
                lab[:, :, 0] = cv2.createCLAHE(2.5, (8, 8)).apply(lab[:, :, 0])
                _, caras2 = self.motor.detect(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR))
                if caras2 is not None:
                    for c in caras2:
                        c = tuple(int(v) for v in c[:4])
                        if not any(self._misma(c, o) for o in cajas):
                            cajas.append(c)
        else:
            gris = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
            detectadas = self.motor.detectMultiScale(
                gris, scaleFactor=1.1, minNeighbors=6, minSize=(30, 30))
            cajas = [tuple(int(v) for v in c) for c in detectadas]

        area_cuadro = ancho * alto
        cajas = [c for c in cajas if (c[2] * c[3]) / area_cuadro >= AREA_MINIMA]
        cajas.sort(key=lambda c: c[2] * c[3], reverse=True)
        return cajas


# ------------------------------------------------------------- REACCIONES

class Senuelo:
    """Trae al frente una ventana de trabajo ya abierta."""

    def __init__(self, patrones, maximizar=True):
        self.patrones = patrones
        self.maximizar = maximizar
        self.ultimo_cambio = 0.0
        hwnd, titulo = ventanas.buscar_ventana(patrones)
        if hwnd:
            print(f"[i] Senuelo encontrado: \"{titulo}\"")
        else:
            print(f"[!] No encontre ninguna ventana que coincida con {patrones}.")
            print("    Abrela antes de que haga falta, o corre --listar para ver titulos.")

    def activar(self):
        if time.time() - self.ultimo_cambio < ESPERA_ENTRE_CAMBIOS:
            return
        hwnd, titulo = ventanas.buscar_ventana(self.patrones)
        if not hwnd:
            print("[!] No hay ventana senuelo abierta. No puedo tapar nada.")
            return
        actual, _ = ventanas.ventana_actual()
        if actual == hwnd:
            return  # el senuelo ya esta al frente, no hay nada que ocultar
        if ventanas.traer_al_frente(hwnd, self.maximizar):
            print(f"[>] Cambiado a \"{titulo}\"")
        else:
            print(f"[!] No pude traer \"{titulo}\" al frente.")
        self.ultimo_cambio = time.time()

    def liberar(self):
        pass


class Cortina:
    """Ventana opaca a pantalla completa, siempre encima."""

    def __init__(self):
        self.root = None
        self.visible = False
        self._listo = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()
        self._listo.wait(timeout=5)

    def _loop(self):
        import tkinter as tk
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.94)
        self.root.configure(bg="#0b0b0f")
        self.root.geometry("%dx%d+0+0" % (self.root.winfo_screenwidth(),
                                          self.root.winfo_screenheight()))
        marco = tk.Frame(self.root, bg="#0b0b0f")
        marco.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(marco, text="Pantalla protegida", fg="#f2f2f5", bg="#0b0b0f",
                 font=("Segoe UI", 34, "bold")).pack()
        tk.Label(marco, text="Se detecto a otra persona frente al monitor.",
                 fg="#9a9aa8", bg="#0b0b0f", font=("Segoe UI", 14)).pack(pady=(14, 0))
        self._listo.set()
        self.root.mainloop()

    def activar(self):
        if self.root and not self.visible:
            self.visible = True
            self.root.after(0, self._subir)

    def _subir(self):
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)

    def liberar(self):
        if self.root and self.visible:
            self.visible = False
            self.root.after(0, self.root.withdraw)


class Bloqueo:
    def activar(self):
        try:
            ctypes.windll.user32.LockWorkStation()
        except AttributeError:
            print("[!] El bloqueo de sesion solo funciona en Windows.")

    def liberar(self):
        pass


# -------------------------------------------------------------------- MAIN

def main():
    ap = argparse.ArgumentParser(description="Detector de mirones por webcam")
    ap.add_argument("--accion", choices=["senuelo", "cortina", "lock"],
                    default="senuelo", help="que hacer al detectar un miron")
    ap.add_argument("--senuelo", default=",".join(SENUELOS_POR_DEFECTO),
                    help="titulos de ventana separados por coma, en orden de prioridad")
    ap.add_argument("--no-maximizar", action="store_true",
                    help="no maximizar la ventana senuelo al traerla")
    ap.add_argument("--debug", action="store_true", help="muestra la vista de la camara")
    ap.add_argument("--listar", action="store_true",
                    help="lista los titulos de las ventanas abiertas y sale")
    ap.add_argument("--camara", type=int, default=0)
    args = ap.parse_args()

    if args.listar:
        v = ventanas.listar_ventanas()
        if not v:
            print("No hay ventanas que listar (o no estas en Windows).")
            return 0
        print("Ventanas visibles ahora mismo:\n")
        for i, (_, titulo) in enumerate(v, 1):
            print(f"{i:3}. {titulo}")
        print("\nUsa un fragmento de estos titulos en --senuelo")
        return 0

    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    cap = cv2.VideoCapture(args.camara, backend)
    if not cap.isOpened():
        print("[X] No pude abrir la webcam. Verifica que ninguna otra app la use.")
        return 1
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)

    detector = DetectorCaras(ANCHO, ALTO)

    if args.accion == "senuelo":
        patrones = [p.strip() for p in args.senuelo.split(",") if p.strip()]
        reaccion = Senuelo(patrones, maximizar=not args.no_maximizar)
    elif args.accion == "cortina":
        reaccion = Cortina()
    else:
        reaccion = Bloqueo()

    con_intruso = sin_intruso = 0
    alerta = False
    intervalo = 1.0 / FPS_OBJETIVO

    print("[i] Guardian activo. Ctrl+C para salir.")
    try:
        while True:
            t0 = time.time()
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2)
                continue

            caras = detector.detectar(frame)
            # la cara mas grande se asume que eres tu; cualquier otra es un miron
            hay_intruso = len(caras) >= 2

            if hay_intruso:
                con_intruso += 1
                sin_intruso = 0
            else:
                sin_intruso += 1
                con_intruso = 0

            if not alerta and con_intruso >= FRAMES_PARA_ALERTA:
                alerta = True
                print(f"[!] {len(caras)} caras detectadas")
                reaccion.activar()
            elif alerta and sin_intruso >= FRAMES_PARA_LIMPIAR:
                alerta = False
                print("[ok] Despejado")
                reaccion.liberar()

            if args.debug:
                for i, (x, y, w, h) in enumerate(caras):
                    color = (0, 200, 0) if i == 0 else (0, 0, 255)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                    cv2.putText(frame, "tu" if i == 0 else "MIRON",
                                (x, max(y - 8, 14)), cv2.FONT_HERSHEY_SIMPLEX,
                                0.6, color, 2)
                cv2.putText(frame, f"caras: {len(caras)}  [{'ALERTA' if alerta else 'ok'}]",
                            (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                cv2.imshow("Guardian - debug (q para salir)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            resto = intervalo - (time.time() - t0)
            if resto > 0:
                time.sleep(resto)

    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
        reaccion.liberar()
        print("[i] Guardian detenido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
