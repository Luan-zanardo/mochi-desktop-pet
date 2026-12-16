"""Está saindo som de um programa? Lê o medidor de pico do mixer de volume do Windows (Core Audio).

Só leitura: não grava, não escuta e não mexe no volume. É o mesmo número que faz a barrinha verde do
"Mixer de volume" subir e descer. Usado pela Música do YouTube para o mascote só dançar quando a música
está tocando de verdade.
"""
import ctypes
from ctypes import wintypes

ole32 = ctypes.WinDLL("ole32")
kernel32 = ctypes.WinDLL("kernel32")


class GUID(ctypes.Structure):
    _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    def __init__(s, texto):
        super().__init__()
        ole32.CLSIDFromString(ctypes.c_wchar_p("{" + texto + "}"), ctypes.byref(s))


CLSID_ENUMERADOR = GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")
IID_ENUMERADOR = GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")
IID_SESSOES2 = GUID("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
IID_CONTROLE2 = GUID("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
IID_MEDIDOR = GUID("C02216F6-8C67-4B5B-9D00-D008E73E0064")
CLSCTX_ALL = 23


def _metodo(obj, indice, *tipos):
    """Função número `indice` da tabela do objeto COM (0-2 são QueryInterface/AddRef/Release)."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *tipos)(vtbl[indice])


def _soltar(obj):
    if obj:
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(obj)


def _qi(obj, iid):
    saida = ctypes.c_void_p()
    _metodo(obj, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(obj, ctypes.byref(iid), ctypes.byref(saida))
    return saida


class _ENTRADA(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ENTRADA)]
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ENTRADA)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def familia(pid):
    """O processo e todos os descendentes (o som do Chrome sai de um processo filho)."""
    snap = kernel32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return {pid}
    pais = {}
    try:
        e = _ENTRADA()
        e.dwSize = ctypes.sizeof(_ENTRADA)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            pais.setdefault(e.th32ParentProcessID, []).append(e.th32ProcessID)
            ok = kernel32.Process32NextW(snap, ctypes.byref(e))
    finally:
        kernel32.CloseHandle(snap)
    saida, fila = {pid}, [pid]
    while fila:
        for filho in pais.get(fila.pop(), []):
            if filho not in saida:
                saida.add(filho)
                fila.append(filho)
    return saida


def pico(pids):
    """Maior pico de áudio (0.0 a 1.0) entre as sessões de som desses processos, no alto-falante padrão.
    Devolve None se o Windows não deixar ler (sem placa de som, serviço de áudio parado...)."""
    pids = set(pids)
    ole32.CoInitialize(None)  # cada thread precisa; chamar de novo é inofensivo
    enum = disp = mgr = lista = None
    try:
        enum = ctypes.c_void_p()
        if ole32.CoCreateInstance(ctypes.byref(CLSID_ENUMERADOR), None, CLSCTX_ALL, ctypes.byref(IID_ENUMERADOR),
                                  ctypes.byref(enum)) != 0:
            return None
        disp = ctypes.c_void_p()
        _metodo(enum, 4, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(enum, 0, 1, ctypes.byref(disp))
        mgr = ctypes.c_void_p()
        _metodo(disp, 3, ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
            disp, ctypes.byref(IID_SESSOES2), CLSCTX_ALL, None, ctypes.byref(mgr))
        lista = ctypes.c_void_p()
        _metodo(mgr, 5, ctypes.POINTER(ctypes.c_void_p))(mgr, ctypes.byref(lista))
        n = ctypes.c_int()
        _metodo(lista, 3, ctypes.POINTER(ctypes.c_int))(lista, ctypes.byref(n))
        maior = 0.0
        for i in range(n.value):
            ses = ctypes.c_void_p()
            _metodo(lista, 4, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(lista, i, ctypes.byref(ses))
            ctl2 = med = None
            try:
                ctl2 = _qi(ses, IID_CONTROLE2)
                pid = wintypes.DWORD()
                if not ctl2 or _metodo(ctl2, 14, ctypes.POINTER(wintypes.DWORD))(ctl2, ctypes.byref(pid)) < 0:
                    continue
                if pid.value not in pids:
                    continue
                med = _qi(ses, IID_MEDIDOR)
                v = ctypes.c_float()
                if med and _metodo(med, 3, ctypes.POINTER(ctypes.c_float))(med, ctypes.byref(v)) >= 0:
                    maior = max(maior, v.value)
            except OSError:
                continue
            finally:
                _soltar(med)
                _soltar(ctl2)
                _soltar(ses)
        return maior
    except OSError:
        return None
    finally:
        for o in (lista, mgr, disp, enum):
            _soltar(o)

