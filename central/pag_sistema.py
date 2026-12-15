"""Sistema: iniciar com o Windows, consumo, logs e diagnóstico, sobre."""
import ctypes
import os
import sys
import threading
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

from . import base as b

VERSAO = "2.1"


class _MEM(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def memoria_mb():
    m = _MEM()
    m.cb = ctypes.sizeof(m)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(m), m.cb):
        return m.WorkingSetSize / 1048576
    return None


class Sistema(b.Pagina):
    def construir(s):
        f, p = s.f, s.pet
        b.titulo(f, "Sistema", "Inicialização, consumo, registros e informações do app.")
        b.secao(f, "Inicialização")
        s.v_inicio = tk.BooleanVar(value=p.inicia_com_windows())
        b.check(f, "Abrir junto com o Windows", s.v_inicio, s._mudou_inicio)
        s.l_inicio = ttk.Label(f, text="Cria um atalho na pasta Inicializar do seu usuário.", style="Dica.TLabel")
        s.l_inicio.pack(anchor="w", padx=(24, 0))

        b.secao(f, "Consumo de recursos")
        s.l_uso = ttk.Label(f, text="", style="P.TLabel", justify="left")
        s.l_uso.pack(anchor="w")
        b.dica(f, "Cada integração ligada usa uma thread leve. Desligada, não consome nada.", 0)

        b.secao(f, "Diagnóstico")
        s.l_diag = ttk.Label(f, text="", style="P.TLabel", justify="left", wraplength=600)
        s.l_diag.pack(anchor="w")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(8, 0))
        s.pasta = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        s.log = os.path.join(s.pasta, "ajudante.log")
        ttk.Button(lin, text="Abrir o log de erros", command=s._abrir_log).pack(side="left", padx=(0, 6))
        ttk.Button(lin, text="Apagar o log", command=s._apagar_log).pack(side="left", padx=(0, 6))
        ttk.Button(lin, text="Abrir a pasta do app", command=lambda: os.startfile(s.pasta)).pack(side="left")
        b.dica(f, "O log só registra erros técnicos. Tokens e conteúdo de mensagens nunca vão para ele.", 0)

        b.secao(f, "Atualizações")
        ttk.Label(f, text="Novas versões são publicadas no GitHub (Releases). Baixe o .zip novo e substitua os "
                          "arquivos, mantendo bitu_config.json e companion_cofre.dat.",
                  style="P.TLabel", wraplength=600, justify="left").pack(anchor="w")

        b.secao(f, "Sobre")
        ttk.Label(f, text=f"Mochi Companion  ·  versão {VERSAO}  ·  Python {sys.version.split()[0]}",
                  style="P.TLabel").pack(anchor="w")
        for t in ("Clique no mascote: ele reage  ·  Arrastar: pega e arremessa",
                  "Duplo clique: loucura aleatória  ·  Botão direito: ações rápidas",
                  "Ícone da bandeja: clique abre esta central, botão direito abre o menu"):
            ttk.Label(f, text=t, style="Dica.TLabel").pack(anchor="w")

    def _mudou_inicio(s):
        ok = s.pet.definir_inicio_windows(s.v_inicio.get())
        real = s.pet.inicia_com_windows()
        s.v_inicio.set(real)
        s.l_inicio.configure(text=("Não consegui criar o atalho. Tente de novo." if not ok else
                                   "Pronto! Ele vai abrir quando você entrar no Windows." if real
                                   else "Ok, ele não abre mais sozinho."))

    def _abrir_log(s):
        if os.path.exists(s.log):
            os.startfile(s.log)
        else:
            s.l_diag.configure(text=s.l_diag.cget("text") + "\nNenhum erro registrado: o log não existe.")

    def _apagar_log(s):
        try:
            os.remove(s.log)
        except OSError:
            pass

    def atualizar(s):
        mb = memoria_mb()
        rod = s.comp.plugins.rodando() if s.comp else []
        mem = f"Memória do app: {mb:.0f} MB\n" if mb else ""
        s.l_uso.configure(text=mem + f"Threads: {threading.active_count()} no total, {len(rod)} de integrações")
        if not s.comp:
            s.l_diag.configure(text="As integrações não carregaram. Veja o log.")
            return
        g = s.comp.plugins
        linhas = []
        for pid, cid in rod:
            est, msg = g.estado_de(pid, cid)
            linhas.append(f"{s.comp.catalogo[pid].nome}{' / ' + cid if cid else ''}: {est}"
                          + (f" ({msg})" if msg else ""))
        tam = os.path.getsize(s.log) / 1024 if os.path.exists(s.log) else 0
        s.l_diag.configure(text=("\n".join(linhas) or "Nenhuma integração rodando.")
                           + f"\nLog de erros: {'%.0f KB' % tam if tam else 'vazio'}")
