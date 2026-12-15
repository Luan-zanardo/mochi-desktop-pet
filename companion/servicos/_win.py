"""Consultas ao Windows usadas pelos plugins (só leitura, só ctypes)."""
import ctypes
import os
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_CONSULTA_LIMITADA = 0x1000


def caminho_processo(pid):
    """Caminho completo do .exe de um processo (ou "" se não der para ler)."""
    h = kernel32.OpenProcess(_CONSULTA_LIMITADA, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def pid_da_janela(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def titulo(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def titulos_do_programa(nome_exe):
    """Títulos de todas as janelas de primeiro nível de um programa (ex.: "spotify.exe")."""
    alvo = nome_exe.lower()
    cache = {}
    saida = []

    def cb(hwnd, _):
        t = titulo(hwnd)
        if t:
            pid = pid_da_janela(hwnd)
            if pid not in cache:
                cache[pid] = os.path.basename(caminho_processo(pid)).lower()
            if cache[pid] == alvo:
                saida.append(t)
        return True

    user32.EnumWindows(_ENUM(cb), 0)
    return saida


def programa_em_foco():
    """(caminho do .exe, título) da janela em primeiro plano."""
    h = user32.GetForegroundWindow()
    if not h:
        return "", ""
    return caminho_processo(pid_da_janela(h)), titulo(h)


class _ENERGIA(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


def bateria():
    """{"tem_bateria", "na_tomada", "porcento"} ou None se o Windows não informar."""
    st = _ENERGIA()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(st)):
        return None
    tem = not (st.BatteryFlag & 128) and st.BatteryFlag != 255
    pct = st.BatteryLifePercent if st.BatteryLifePercent <= 100 else None
    return {"tem_bateria": tem, "na_tomada": st.ACLineStatus == 1, "porcento": pct}
