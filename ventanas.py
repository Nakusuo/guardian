"""
ventanas.py - control de ventanas en Windows mediante ctypes (sin dependencias).

Permite listar las ventanas visibles y traer una al frente, que es lo que
necesita el modo senuelo de Guardian.
"""

import ctypes
import sys

ES_WINDOWS = sys.platform == "win32"

if ES_WINDOWS:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]

    ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    SW_RESTORE = 9
    SW_MAXIMIZE = 3
    SW_MINIMIZE = 6
    VK_MENU = 0x12
    KEYEVENTF_KEYUP = 0x02


def listar_ventanas():
    """[(hwnd, titulo)] de todas las ventanas visibles con titulo."""
    if not ES_WINDOWS:
        return []
    encontradas = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        largo = user32.GetWindowTextLengthW(hwnd)
        if largo == 0:
            return True
        buf = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buf, largo + 1)
        titulo = buf.value.strip()
        if titulo:
            encontradas.append((hwnd, titulo))
        return True

    user32.EnumWindows(ENUM_PROC(callback), 0)
    return encontradas


def buscar_ventana(patrones):
    """Primera ventana cuyo titulo contenga alguno de los patrones (sin importar
    mayusculas). Respeta el orden de prioridad de la lista."""
    ventanas = listar_ventanas()
    for patron in patrones:
        p = patron.lower()
        for hwnd, titulo in ventanas:
            if p in titulo.lower():
                return hwnd, titulo
    return None, None


def ventana_actual():
    if not ES_WINDOWS:
        return None, None
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, None
    largo = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(largo + 1)
    user32.GetWindowTextW(hwnd, buf, largo + 1)
    return hwnd, buf.value


def traer_al_frente(hwnd, maximizar=False):
    """Windows bloquea SetForegroundWindow desde procesos en segundo plano.
    Se combinan tres tecnicas para saltar esa restriccion."""
    if not ES_WINDOWS or not hwnd:
        return False

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    elif maximizar:
        user32.ShowWindow(hwnd, SW_MAXIMIZE)

    # 1) simular ALT engana al gestor de foco
    user32.keybd_event(VK_MENU, 0, 0, 0)
    ok = user32.SetForegroundWindow(hwnd)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)

    if not ok:
        # 2) adjuntar el hilo de entrada de la ventana activa
        hilo_destino = user32.GetWindowThreadProcessId(hwnd, None)
        hilo_actual = kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(hilo_actual, hilo_destino, True)
        ok = user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(hilo_actual, hilo_destino, False)

    # 3) ultimo recurso
    user32.BringWindowToTop(hwnd)
    if maximizar:
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
    return bool(ok)


def minimizar(hwnd):
    if ES_WINDOWS and hwnd:
        user32.ShowWindow(hwnd, SW_MINIMIZE)


if __name__ == "__main__":
    if not ES_WINDOWS:
        print("Este modulo solo funciona en Windows.")
        sys.exit(1)
    print("Ventanas visibles ahora mismo:\n")
    for i, (hwnd, titulo) in enumerate(listar_ventanas(), 1):
        print(f"{i:3}. {titulo}")
    print("\nUsa un fragmento de estos titulos en --senuelo")
