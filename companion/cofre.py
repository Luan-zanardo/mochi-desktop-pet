"""Cofre de segredos (tokens de acesso, tokens de atualização, chaves de API).

Os segredos ficam num arquivo criptografado com a DPAPI do Windows (CryptProtectData): só o seu
usuário do Windows, neste PC, consegue abrir. Nada de segredo vai para o bitu_config.json, para logs
ou para a rede. Funciona com segredos grandes (tokens da Microsoft passam de 2 KB, o que não cabe
no Gerenciador de Credenciais).
"""
import ctypes
import json
import os
import threading
from ctypes import wintypes

_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_crypt32.CryptProtectData.argtypes = [ctypes.POINTER(_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_BLOB),
                                      ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB)]
_crypt32.CryptProtectData.restype = wintypes.BOOL
_crypt32.CryptUnprotectData.argtypes = [ctypes.POINTER(_BLOB), ctypes.c_void_p, ctypes.POINTER(_BLOB),
                                        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB)]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_UI_FORBIDDEN = 0x1
_ENTROPIA = b"Mochi-Companion-cofre-v1"


class ErroCofre(Exception):
    pass


def _blob(dados):
    buf = ctypes.create_string_buffer(dados, len(dados))
    return _BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def proteger(dados: bytes) -> bytes:
    entrada, _b1 = _blob(dados)
    ent, _b2 = _blob(_ENTROPIA)
    saida = _BLOB()
    if not _crypt32.CryptProtectData(ctypes.byref(entrada), "Mochi", ctypes.byref(ent), None, None,
                                     _UI_FORBIDDEN, ctypes.byref(saida)):
        raise ErroCofre(f"DPAPI recusou criptografar (erro {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        _kernel32.LocalFree(saida.pbData)


def abrir(dados: bytes) -> bytes:
    entrada, _b1 = _blob(dados)
    ent, _b2 = _blob(_ENTROPIA)
    saida = _BLOB()
    if not _crypt32.CryptUnprotectData(ctypes.byref(entrada), None, ctypes.byref(ent), None, None,
                                       _UI_FORBIDDEN, ctypes.byref(saida)):
        raise ErroCofre("não foi possível abrir o cofre (foi criado por outro usuário ou outro PC?)")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        _kernel32.LocalFree(saida.pbData)


class Cofre:
    """Guarda segredos por chave ("plugin:conta:nome"). Seguro para usar de várias threads."""

    def __init__(s, arquivo):
        s.arquivo = arquivo
        s._trava = threading.Lock()

    def _ler(s):
        if not os.path.exists(s.arquivo):
            return {}
        with open(s.arquivo, "rb") as f:
            bruto = f.read()
        if not bruto:
            return {}
        return json.loads(abrir(bruto).decode("utf-8"))

    def _gravar(s, dados):
        tmp = s.arquivo + ".tmp"
        with open(tmp, "wb") as f:
            f.write(proteger(json.dumps(dados).encode("utf-8")))
        os.replace(tmp, s.arquivo)

    def guardar(s, chave, valor):
        with s._trava:
            d = s._ler()
            d[chave] = valor
            s._gravar(d)

    def ler(s, chave, padrao=None):
        with s._trava:
            try:
                return s._ler().get(chave, padrao)
            except (ErroCofre, ValueError):
                return padrao

    def apagar(s, chave):
        with s._trava:
            d = s._ler()
            if d.pop(chave, None) is not None:
                s._gravar(d)

    def apagar_prefixo(s, prefixo):
        """Apaga todos os segredos de um plugin ou conta (ex.: "spotify:" ou "gmail:a1b2:")."""
        with s._trava:
            d = s._ler()
            novos = {k: v for k, v in d.items() if not k.startswith(prefixo)}
            if len(novos) != len(d):
                s._gravar(novos)
            return len(d) - len(novos)

    def chaves(s):
        """Só os nomes (para a página de Privacidade mostrar o que está guardado)."""
        with s._trava:
            try:
                return sorted(s._ler().keys())
            except (ErroCofre, ValueError):
                return []
