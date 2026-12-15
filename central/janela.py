"""Central do Mochi: janela com navegação lateral (abre pelo clique no ícone da bandeja).

Cada página é uma classe num arquivo próprio (pag_*.py) com construir() e atualizar(). As páginas são
criadas só quando abertas pela primeira vez, e atualizar() roda a cada ~1 s só na página visível.
"""
import time
import tkinter as tk
from tkinter import ttk

import aparencia as apc

from . import base as b
from .pag_inicio import Inicio
from .pag_mascote import Animacoes, Mascote, Rede
from .pag_notificacoes import PaginaNotificacoes
from .pag_plugins import Catalogo, DetalhePlugin
from .pag_privacidade import Privacidade
from .pag_sistema import Sistema

MENU = [
    ("inicio", "🏠  Início", Inicio),
    ("plugins", "🧩  Plugins e integrações", Catalogo),
    ("notificacoes", "🔔  Notificações", PaginaNotificacoes),
    ("mascote", "🐾  Mascote", Mascote),
    ("animacoes", "💃  Animações e jeitinho", Animacoes),
    ("rede", "🌐  Rede e amigos", Rede),
    ("privacidade", "🔒  Privacidade", Privacidade),
    ("sistema", "⚙️  Sistema", Sistema),
]
# nomes das abas da janela antiga (painel.py), para quem ainda chama com eles
ABAS_ANTIGAS = {"geral": "mascote", "comportamento": "animacoes", "rede": "rede", "jira": ("plugin", "jira"),
                "sobre": "sistema"}


class Central(tk.Toplevel):
    def __init__(s, root, pet, icone=None, aba=None):
        super().__init__(root)
        s.pet = pet
        s.comp = getattr(pet, "companion", None)
        s.title(f"{pet.nome} - Central")
        s.configure(bg=b.FUNDO)
        s.minsize(820, 560)
        s.geometry("900x640")
        if icone:
            try:
                s.iconbitmap(icone)
            except tk.TclError:
                pass
        s.protocol("WM_DELETE_WINDOW", s.destroy)
        b.estilos(s)
        s.t0 = time.monotonic()
        s.prox_piscada = s.t0 + 2
        s._cabecalho()

        corpo = tk.Frame(s, bg=b.FUNDO)
        corpo.pack(fill="both", expand=True)
        s.lateral = tk.Frame(corpo, bg=b.LILAS, width=210)
        s.lateral.pack(side="left", fill="y")
        s.lateral.pack_propagate(False)
        s.area = tk.Frame(corpo, bg=b.CARTAO)
        s.area.pack(side="left", fill="both", expand=True)
        s.botoes_menu = {}
        for chave, rotulo, _ in MENU:
            lb = tk.Label(s.lateral, text=rotulo, anchor="w", bg=b.LILAS, fg=b.ROXO_ESCURO, font=("Segoe UI", 10),
                          padx=16, pady=9, cursor="hand2")
            lb.pack(fill="x")
            lb.bind("<Button-1>", lambda e, c=chave: s.ir(c))
            lb.bind("<Enter>", lambda e, w=lb, c=chave: w.configure(bg="#DCD2FF") if c != s.atual else None)
            lb.bind("<Leave>", lambda e, w=lb, c=chave: w.configure(bg=b.LILAS) if c != s.atual else None)
            s.botoes_menu[chave] = lb
        tk.Label(s.lateral, text="As mudanças valem na hora\ne ficam salvas.", bg=b.LILAS, fg=b.CINZA,
                 font=("Segoe UI", 8), justify="left").pack(side="bottom", anchor="w", padx=16, pady=12)

        s.paginas = {}          # chave -> instância
        s.atual = None
        s.mostrar(aba)
        s._animar()

    # ---------- navegação ----------
    def ir(s, chave, param=None):
        """Abre uma página. Para a página de um plugin: ir("plugin", "spotify_local")."""
        k = (chave, param) if chave == "plugin" else chave
        if s.atual is not None and s.atual in s.paginas:
            s.paginas[s.atual].quadro.pack_forget()
        if k not in s.paginas:
            if chave == "plugin":
                pag = DetalhePlugin(s, s.area, param)
            else:
                cls = next(c for ch, _, c in MENU if ch == chave)
                pag = cls(s, s.area)
            s.paginas[k] = pag
        pag = s.paginas[k]
        pag.quadro.pack(fill="both", expand=True)
        pag.quadro.topo()
        s.atual = k
        marcado = "plugins" if chave == "plugin" else chave
        for ch, lb in s.botoes_menu.items():
            ativo = ch == marcado
            lb.configure(bg=b.CARTAO if ativo else b.LILAS, font=("Segoe UI", 10, "bold" if ativo else "normal"))
        try:
            pag.atualizar()
        except tk.TclError:
            pass

    def recriar(s, chave, param=None):
        """Descarta uma página (ex.: depois de desconectar tudo) para ela ser montada de novo."""
        k = (chave, param) if chave == "plugin" else chave
        pag = s.paginas.pop(k, None)
        if pag:
            pag.quadro.destroy()
        if s.atual == k:
            s.atual = None
            s.ir(chave, param)

    def mostrar(s, aba=None):
        destino = ABAS_ANTIGAS.get(aba, aba)
        if isinstance(destino, tuple):
            s.ir(*destino)
        elif destino in [m[0] for m in MENU]:
            s.ir(destino)
        elif s.atual is None:
            s.ir("inicio")
        s.deiconify()
        s.lift()
        s.attributes("-topmost", True)
        s.after(200, lambda: s.winfo_exists() and s.attributes("-topmost", False))
        s.focus_force()
        if not getattr(s, "_posicionada", False):
            s._posicionada = True
            s.update_idletasks()
            x = s.winfo_screenwidth() - 900 - 30
            y = s.winfo_screenheight() - 640 - 90
            s.geometry(f"+{max(0, x)}+{max(0, y)}")

    # ---------- cabeçalho (o mesmo da janela antiga) ----------
    def _cabecalho(s):
        pet = s.pet
        cab = tk.Frame(s, bg=b.ROXO)
        cab.pack(fill="x")
        s.cv = tk.Canvas(cab, width=110, height=96, bg=b.ROXO, highlightthickness=0)
        s.cv.pack(side="left", padx=(16, 6), pady=8)
        txt = tk.Frame(cab, bg=b.ROXO)
        txt.pack(side="left", fill="y", pady=10)
        s.l_nome = tk.Label(txt, text=pet.nome, font=("Segoe UI", 18, "bold"), fg="#FFFFFF", bg=b.ROXO)
        s.l_nome.pack(anchor="w")
        s.l_estado = tk.Label(txt, text="", font=("Segoe UI", 10), fg="#E4DCFF", bg=b.ROXO)
        s.l_estado.pack(anchor="w")
        bts = tk.Frame(txt, bg=b.ROXO)
        bts.pack(anchor="w", pady=(8, 0))
        ttk.Button(bts, text="Editar aparência...", command=pet.abrir_editor).pack(side="left", padx=(0, 6))
        s.b_sumir = ttk.Menubutton(bts, text="Sumir por um tempo")
        s.m_sumir = tk.Menu(s.b_sumir, tearoff=0)
        for rot, mins in (("5 minutos", 5), ("15 minutos", 15), ("30 minutos", 30), ("1 hora", 60),
                          ("2 horas", 120), ("Até eu chamar", None)):
            s.m_sumir.add_command(label=rot, command=lambda m=mins: s.pet.sumir(m))
        s.b_sumir["menu"] = s.m_sumir
        s.b_aparecer = ttk.Button(bts, text="Aparecer agora", command=pet.aparecer)

    def _atualizar_cabecalho(s):
        p = s.pet
        s.l_nome.configure(text=p.nome)
        s.title(f"{p.nome} - Central")
        if p.oculto:
            m = p.minutos_oculto()
            est = f"Escondido · volta em {m} min" if m else "Escondido até você chamar"
        elif getattr(p, "gamer", None):
            est = "Modo gamer: escondido enquanto você joga"
        elif p.present:
            est = "Dançando 🎵" if getattr(p, "musica", None) else (
                "Paradinho na sua tela" if p.parado.get() else "Passeando na sua tela")
        else:
            onde = p.onde_esta()
            est = f"Visitando o PC do {onde}" if onde else "Viajando pela rede..."
        if p.visitantes:
            est += f"  ·  {len(p.visitantes)} visita(s) aqui"
        s.l_estado.configure(text=est)
        if p.oculto:
            s.b_sumir.pack_forget()
            if not s.b_aparecer.winfo_ismapped():
                s.b_aparecer.pack(side="left", padx=(0, 6))
        else:
            s.b_aparecer.pack_forget()
            if not s.b_sumir.winfo_ismapped():
                s.b_sumir.pack(side="left", padx=(0, 6))
        if s.comp:
            n = s.comp.notificacoes.nao_lidas()
            s.botoes_menu["notificacoes"].configure(text=f"🔔  Notificações ({n})" if n else "🔔  Notificações")

    def _animar(s):
        if not s.winfo_exists():
            return
        try:
            s._desenhar()
            s._tique = getattr(s, "_tique", 0) + 1
            if s._tique % 8 == 1:  # ~1x por segundo
                s._atualizar_cabecalho()
                if s.atual in s.paginas:
                    s.paginas[s.atual].atualizar()
        except tk.TclError:
            return
        s.after(120, s._animar)

    def _desenhar(s):
        cv = s.cv
        cv.delete("all")
        agora = time.monotonic()
        if agora > s.prox_piscada + 0.15:
            s.prox_piscada = agora + 2 + (agora * 7 % 3)
        piscando = s.prox_piscada <= agora <= s.prox_piscada + 0.15
        S = 6
        x0 = (110 - apc.W * S) / 2
        y0 = 96 - apc.H * S - 6
        oculto = s.pet.oculto or getattr(s.pet, "gamer", None)
        vel = 4.4 if getattr(s.pet, "musica", None) else 2.2
        pulo = -abs(((agora - s.t0) * vel) % 2 - 1) * 4 if not oculto else 0
        cv.create_oval(x0 + 6, 96 - 9, x0 + apc.W * S - 6, 96 - 3, fill="#4A3B78", outline="")
        if oculto:
            cv.create_text(55, 48, text="zzz...", font=("Segoe UI", 12, "bold"), fill="#E4DCFF")
            return
        apc.desenhar(lambda a, b_, c, d, cor: cv.create_rectangle(a, b_, c, d, fill=cor, outline=""),
                     x0, y0 + pulo, S, s.pet.ap, facing=1, blink=piscando, eyes="happy" if pulo < -3.5 else "normal")

