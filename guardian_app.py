"""
Guardian - version con ventana (sin linea de comandos)
=======================================================
Interfaz grafica para el detector de mirones. Pensada para que alguien
sin conocimientos tecnicos solo elija una ventana y presione Iniciar.

Para correrlo tal cual:   python guardian_app.py
Para convertirlo en .exe: doble clic en construir_exe.bat
"""

from collections import deque
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import cv2

import ventanas
from guardian import (DetectorCaras, SENUELOS_POR_DEFECTO, ANCHO, ALTO,
                      FRAMES_PARA_ALERTA, FRAMES_PARA_LIMPIAR,
                      ESPERA_ENTRE_CAMBIOS, FPS_OBJETIVO)

COLOR_FONDO = "#1e1e24"
COLOR_TEXTO = "#e8e8ee"
COLOR_SUAVE = "#9a9aa8"
COLOR_OK = "#4ec07a"
COLOR_ALERTA = "#e4574c"
COLOR_INACTIVO = "#6b6b78"


CONFIG = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                      "Guardian", "config.json")


def cargar_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def guardar_config(datos):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
    except Exception:
        pass


def ruta_recurso(nombre):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), nombre)


MOVIMIENTO_MIN = 0.03      # fraccion del cuadro que debe cambiar para contar como "alguien paso"
MOVIMIENTO_MAX = 0.60      # si cambia mas que esto fue la luz/exposicion, no una persona
VENTANA_VISTA = "Guardian - vista de camara"
RES_ANCHO, RES_ALTO = 1280, 720   # mas resolucion = ve caras mas lejanas


class DetectorMovimiento:
    """Detecta personas que cruzan por detras: cambios grandes en la imagen,
    ignorando la zona de quien usa la PC (cajas de caras y todo lo de abajo)."""

    def __init__(self):
        self.previo = None

    def hay_movimiento(self, frame, cajas_caras):
        pequeno = cv2.resize(frame, (160, 90))
        gris = cv2.GaussianBlur(cv2.cvtColor(pequeno, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        previo, self.previo = self.previo, gris
        if previo is None:
            return False
        dif = cv2.threshold(cv2.absdiff(gris, previo), 25, 255, cv2.THRESH_BINARY)[1]
        alto, ancho = frame.shape[:2]
        ex, ey = 160 / ancho, 90 / alto
        for (x, y, w, h) in cajas_caras:   # tapa al usuario: su cara ensanchada hacia abajo
            x0 = max(0, int((x - w * 0.8) * ex))
            x1 = min(160, int((x + w * 1.8) * ex))
            y0 = max(0, int((y - h * 0.3) * ey))
            dif[y0:, x0:x1] = 0
        fraccion = cv2.countNonZero(dif) / dif.size
        return MOVIMIENTO_MIN <= fraccion <= MOVIMIENTO_MAX


class Vigilante(threading.Thread):
    """Hilo que mira la camara y avisa a la interfaz por una cola."""

    def __init__(self, patrones, maximizar, avisos, usar_movimiento=True, vista=None):
        super().__init__(daemon=True)
        self.vista = vista or threading.Event()   # si esta activo: muestra lo que ve la camara
        self.usar_movimiento = usar_movimiento
        self.patrones = patrones
        self.maximizar = maximizar
        self.avisos = avisos
        self.detener = threading.Event()
        self.ultimo_cambio = 0.0

    def aviso(self, tipo, texto=""):
        self.avisos.put((tipo, texto))

    def run(self):
        import sys
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        cap = cv2.VideoCapture(0, backend)
        if not cap.isOpened():
            self.aviso("error", "No pude abrir la camara.\n\n"
                                "Cierra Zoom, Teams o Meet e intenta de nuevo.")
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, RES_ANCHO)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, RES_ALTO)

        try:
            detector = DetectorCaras(RES_ANCHO, RES_ALTO)
            movimiento = DetectorMovimiento()
        except Exception as e:
            cap.release()
            self.aviso("error", f"No pude iniciar el detector.\n\n{e}")
            return

        self.aviso("listo")
        historial = deque(maxlen=8)    # ultimos cuadros: hubo intruso si/no
        sin = 0
        alerta = False
        ventana_vista = False
        ultimo_info = 0.0
        intervalo = 1.0 / FPS_OBJETIVO

        while not self.detener.is_set():
            t0 = time.time()
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2)
                continue

            caras = detector.detectar(frame)
            mov = movimiento.hay_movimiento(frame, caras) if self.usar_movimiento else False
            intruso = len(caras) >= 2 or mov
            historial.append(intruso)
            sin = 0 if intruso else sin + 1

            # tolera que la cara "parpadee": basta con 4 de los ultimos 8 cuadros
            if sum(historial) >= 4:
                resultado = self._cambiar()       # respeta la espera entre cambios
                if not alerta:
                    alerta = True
                    self.aviso("alerta", resultado)
            elif alerta and sin >= FRAMES_PARA_LIMPIAR:
                alerta = False
                self.aviso("despejado")

            if time.time() - ultimo_info > 0.5 and not alerta:
                ultimo_info = time.time()
                self.aviso("info", f"Vigilando - ve {len(caras)} cara(s)")

            if self.vista.is_set():
                self._dibujar(frame, caras, mov, alerta)
                ventana_vista = True
            elif ventana_vista:
                cv2.destroyWindow(VENTANA_VISTA)
                ventana_vista = False

            resto = intervalo - (time.time() - t0)
            if resto > 0:
                time.sleep(resto)

        if ventana_vista:
            cv2.destroyWindow(VENTANA_VISTA)
        cap.release()
        self.aviso("detenido")

    def _dibujar(self, frame, caras, mov, alerta):
        img = cv2.resize(frame, (640, 360))
        k = 640 / frame.shape[1]
        for i, (x, y, w, h) in enumerate(caras):
            color = (122, 192, 78) if i == 0 else (76, 87, 228)   # 1ra = tu, resto = intruso
            cv2.rectangle(img, (int(x * k), int(y * k)), (int((x + w) * k), int((y + h) * k)), color, 2)
        texto = f"caras: {len(caras)}   movimiento: {'SI' if mov else 'no'}"
        if alerta:
            texto += "   ALERTA"
        cv2.putText(img, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(img, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow(VENTANA_VISTA, img)
        cv2.waitKey(1)

    def _cambiar(self):
        if time.time() - self.ultimo_cambio < ESPERA_ENTRE_CAMBIOS:
            return ""
        hwnd, titulo = ventanas.buscar_ventana(self.patrones)
        if not hwnd:
            return "No encontre la ventana elegida"
        actual, _ = ventanas.ventana_actual()
        if actual == hwnd:
            return ""
        ventanas.traer_al_frente(hwnd, self.maximizar)
        self.ultimo_cambio = time.time()
        return f"Cambiado a {titulo}"


class App:
    def __init__(self, root):
        self.root = root
        self.vigilante = None
        self.avisos = queue.Queue()

        root.title("Guardian")
        root.configure(bg=COLOR_FONDO)
        root.resizable(False, False)
        root.geometry("440x390")
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        try:
            root.iconbitmap(ruta_recurso("guardian.ico"))
        except Exception:
            pass
        self.config = cargar_config()

        tk.Label(root, text="Guardian", bg=COLOR_FONDO, fg=COLOR_TEXTO,
                 font=("Segoe UI", 20, "bold")).pack(pady=(22, 2))
        tk.Label(root, text="Cambia de ventana cuando alguien mira tu pantalla",
                 bg=COLOR_FONDO, fg=COLOR_SUAVE,
                 font=("Segoe UI", 9)).pack(pady=(0, 18))

        caja = tk.Frame(root, bg=COLOR_FONDO)
        caja.pack(fill="x", padx=28)

        tk.Label(caja, text="Cambiar a esta ventana:", bg=COLOR_FONDO,
                 fg=COLOR_TEXTO, font=("Segoe UI", 10)).pack(anchor="w")

        fila = tk.Frame(caja, bg=COLOR_FONDO)
        fila.pack(fill="x", pady=(6, 0))
        self.combo = ttk.Combobox(fila, state="readonly", font=("Segoe UI", 10))
        self.combo.pack(side="left", fill="x", expand=True)
        tk.Button(fila, text="↻", command=self.refrescar, width=3,
                  bg="#33333d", fg=COLOR_TEXTO, relief="flat",
                  activebackground="#44444f", cursor="hand2").pack(side="left", padx=(6, 0))

        self.maximizar = tk.BooleanVar(value=self.config.get("maximizar", True))
        tk.Checkbutton(caja, text="Maximizar esa ventana al cambiar",
                       variable=self.maximizar, bg=COLOR_FONDO, fg=COLOR_SUAVE,
                       selectcolor=COLOR_FONDO, activebackground=COLOR_FONDO,
                       activeforeground=COLOR_TEXTO, font=("Segoe UI", 9),
                       cursor="hand2").pack(anchor="w", pady=(10, 0))

        self.movimiento = tk.BooleanVar(value=self.config.get("movimiento", True))
        tk.Checkbutton(caja, text="Tambien avisar si alguien pasa por detras",
                       variable=self.movimiento, bg=COLOR_FONDO, fg=COLOR_SUAVE,
                       selectcolor=COLOR_FONDO, activebackground=COLOR_FONDO,
                       activeforeground=COLOR_TEXTO, font=("Segoe UI", 9),
                       cursor="hand2").pack(anchor="w", pady=(4, 0))

        self.vista = threading.Event()
        self.ver = tk.BooleanVar(value=False)
        tk.Checkbutton(caja, text="Ver lo que ve la camara (para probar)",
                       variable=self.ver, command=self._alternar_vista,
                       bg=COLOR_FONDO, fg=COLOR_SUAVE,
                       selectcolor=COLOR_FONDO, activebackground=COLOR_FONDO,
                       activeforeground=COLOR_TEXTO, font=("Segoe UI", 9),
                       cursor="hand2").pack(anchor="w", pady=(4, 0))

        self.boton = tk.Button(root, text="Iniciar proteccion", command=self.alternar,
                               bg=COLOR_OK, fg="#10261a", relief="flat",
                               font=("Segoe UI", 11, "bold"), cursor="hand2",
                               activebackground="#5fd98a")
        self.boton.pack(fill="x", padx=28, pady=(22, 14), ipady=8)

        estado = tk.Frame(root, bg=COLOR_FONDO)
        estado.pack(fill="x", padx=28)
        self.punto = tk.Canvas(estado, width=10, height=10, bg=COLOR_FONDO,
                               highlightthickness=0)
        self.punto.pack(side="left")
        self.circulo = self.punto.create_oval(1, 1, 9, 9, fill=COLOR_INACTIVO, outline="")
        self.etiqueta = tk.Label(estado, text="Detenido", bg=COLOR_FONDO,
                                 fg=COLOR_SUAVE, font=("Segoe UI", 9))
        self.etiqueta.pack(side="left", padx=(8, 0))

        self.refrescar()
        self.root.after(120, self.revisar_avisos)

    # ----------------------------------------------------------- interfaz

    def refrescar(self):
        titulos = [t for _, t in ventanas.listar_ventanas()]
        titulos = [t for t in titulos if t and t != "Guardian"]
        if not titulos:
            titulos = SENUELOS_POR_DEFECTO
        guardada = self.config.get("senuelo", "")
        if guardada and guardada not in titulos:
            titulos = [guardada] + titulos
        self.combo["values"] = titulos
        if guardada and not self.combo.get():
            self.combo.set(guardada)
        if titulos and not self.combo.get():
            preferida = next(
                (t for t in titulos
                 if any(p.lower() in t.lower() for p in SENUELOS_POR_DEFECTO)),
                titulos[0])
            self.combo.set(preferida)

    def _alternar_vista(self):
        (self.vista.set if self.ver.get() else self.vista.clear)()

    def estado(self, texto, color):
        self.etiqueta.config(text=texto)
        self.punto.itemconfig(self.circulo, fill=color)

    def alternar(self):
        if self.vigilante and self.vigilante.is_alive():
            self.parar()
        else:
            self.arrancar()

    def arrancar(self):
        elegida = self.combo.get().strip()
        if not elegida:
            messagebox.showwarning(
                "Falta elegir una ventana",
                "Abre el Excel o Word que quieres usar de tapadera,\n"
                "presiona el boton de refrescar y eligelo en la lista.")
            return
        self.config.update(senuelo=elegida, maximizar=self.maximizar.get(),
                           movimiento=self.movimiento.get())
        guardar_config(self.config)
        self.vigilante = Vigilante([elegida], self.maximizar.get(), self.avisos,
                                 self.movimiento.get(), self.vista)
        self.vigilante.start()
        self.boton.config(text="Detener", bg=COLOR_ALERTA, fg="#2b0f0d",
                          activebackground="#f06a60")
        self.estado("Iniciando camara...", COLOR_SUAVE)

    def parar(self):
        if self.vigilante:
            self.vigilante.detener.set()
        self.boton.config(text="Iniciar proteccion", bg=COLOR_OK, fg="#10261a",
                          activebackground="#5fd98a")
        self.estado("Detenido", COLOR_INACTIVO)

    def revisar_avisos(self):
        try:
            while True:
                tipo, texto = self.avisos.get_nowait()
                if tipo == "listo":
                    self.estado("Protegido - vigilando", COLOR_OK)
                elif tipo == "info":
                    if self.etiqueta.cget("text").startswith(("Protegido", "Vigilando", "Iniciando")):
                        self.estado(texto, COLOR_OK)
                elif tipo == "alerta":
                    self.estado(texto or "Alguien detectado", COLOR_ALERTA)
                elif tipo == "despejado":
                    self.estado("Vigilando - despejado", COLOR_OK)
                elif tipo == "detenido":
                    self.estado("Detenido", COLOR_INACTIVO)
                elif tipo == "error":
                    self.parar()
                    messagebox.showerror("Guardian", texto)
        except queue.Empty:
            pass
        self.root.after(120, self.revisar_avisos)

    def cerrar(self):
        self.parar()
        time.sleep(0.2)
        self.root.destroy()


if __name__ == "__main__":
    raiz = tk.Tk()
    app = App(raiz)
    if "--auto" in sys.argv and app.config.get("senuelo"):
        # arranque con Windows: empieza a vigilar y se minimiza
        raiz.after(1500, lambda: (app.arrancar(), raiz.iconify()))
    raiz.mainloop()
