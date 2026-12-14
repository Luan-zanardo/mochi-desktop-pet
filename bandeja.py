"""Ícone na bandeja do Windows (área de notificação, perto do relógio), só com ctypes.

O laço de eventos do tkinter despacha as mensagens de todas as janelas da thread,
então a janelinha invisível criada aqui recebe os cliques no ícone sem thread extra.

IMPORTANTE: a função de janela (_wndproc) roda DENTRO do despacho do Tcl. Chamar o
tkinter dali (até um simples root.after) derruba o Python com "PyEval_RestoreThread".
Por isso ela só anota o clique numa fila, e o laço principal chama processar().
"""

import ctypes
from collections import deque
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                ("szTip", ctypes.c_wchar * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", ctypes.c_wchar * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", ctypes.c_wchar * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", wintypes.HICON)]


user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wintypes.ATOM
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int,
                              ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE
user32.DestroyIcon.argtypes = [wintypes.HICON]
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

WM_APP_TRAY = 0x8000 + 17
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10


class Bandeja:
    def __init__(self, icone_arq, dica, ao_clicar, ao_menu):
        """ao_clicar() no clique esquerdo; ao_menu() no clique direito."""
        self.ao_clicar, self.ao_menu = ao_clicar, ao_menu
        self.eventos = deque(maxlen=8)
        self.hicon = None
        self._proc = WNDPROC(self._wndproc)  # guardar referência (senão o GC apaga)
        hinst = kernel32.GetModuleHandleW(None)
        nome_classe = f"BichinhoBandeja{id(self)}"
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = nome_classe
        user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(0, nome_classe, "bichinho", 0, 0, 0, 0, 0, None, None, hinst, None)
        self.msg_taskbar = user32.RegisterWindowMessageW("TaskbarCreated")
        self.nid = NOTIFYICONDATAW()
        self.nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        self.nid.hWnd = self.hwnd
        self.nid.uID = 1
        self.nid.uCallbackMessage = WM_APP_TRAY
        self.nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        self._carregar(icone_arq)
        self.nid.szTip = dica[:127]
        self.ok = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self.nid)))

    def _carregar(self, icone_arq):
        sm = user32.GetSystemMetrics(49)  # SM_CXSMICON
        novo = user32.LoadImageW(None, icone_arq, IMAGE_ICON, sm, sm, LR_LOADFROMFILE)
        if novo:
            antigo = self.hicon
            self.hicon = novo
            self.nid.hIcon = novo
            if antigo:
                user32.DestroyIcon(antigo)

    def atualizar(self, icone_arq=None, dica=None):
        if icone_arq:
            self._carregar(icone_arq)
        if dica:
            self.nid.szTip = dica[:127]
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self.nid))

    def remover(self):
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self.nid))
        if self.hicon:
            user32.DestroyIcon(self.hicon)
            self.hicon = None
        user32.DestroyWindow(self.hwnd)

    def processar(self):
        """Chame no laço principal (fora do despacho do Windows): executa os cliques anotados."""
        while self.eventos:
            evento = self.eventos.popleft()
            if evento == WM_LBUTTONUP and self.ao_clicar:
                self.ao_clicar()
            elif evento == WM_RBUTTONUP and self.ao_menu:
                self.ao_menu()

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_APP_TRAY:
                evento = lparam & 0xFFFF
                if evento in (WM_LBUTTONUP, WM_RBUTTONUP):
                    self.eventos.append(evento)  # só anota; quem age é processar()
                return 0
            if msg == self.msg_taskbar:  # o Explorer reiniciou: põe o ícone de volta
                shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self.nid))
                return 0
        except Exception:
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
