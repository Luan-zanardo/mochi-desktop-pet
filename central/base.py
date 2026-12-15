"""Peças visuais compartilhadas pelas páginas da Central (cores, área com rolagem, seções, controles)."""
import tkinter as tk
from tkinter import ttk

FUNDO = "#F7F3FF"
CARTAO = "#FFFFFF"
ROXO = "#5B4B8A"
ROXO_ESCURO = "#3F3270"
LILAS = "#E9E2FF"
CINZA = "#77708A"
BORDA = "#E2DAF5"
FONTE = ("Segoe UI", 10)
VERDE, AMARELO, VERMELHO, AZUL, CINZA_CLARO = "#2E9E5B", "#C98A00", "#D64545", "#3F6FD8", "#9A93AD"

COR_ESTADO = {"ativo": VERDE, "conectando": AZUL, "erro": VERMELHO, "precisa_configurar": AMARELO,
              "desligado": CINZA_CLARO, "planejado": CINZA_CLARO}


def estilos(w):
    st = ttk.Style(w)
    st.configure("P.TFrame", background=CARTAO)
    st.configure("P.TCheckbutton", background=CARTAO, font=FONTE)
    st.configure("P.TRadiobutton", background=CARTAO, font=FONTE)
    st.configure("P.TLabel", background=CARTAO, font=FONTE)
    st.configure("Dica.TLabel", background=CARTAO, font=("Segoe UI", 8), foreground=CINZA)
    st.configure("Secao.TLabel", background=CARTAO, font=("Segoe UI", 11, "bold"), foreground=ROXO)
    st.configure("Titulo.TLabel", background=CARTAO, font=("Segoe UI", 16, "bold"), foreground=ROXO_ESCURO)
    st.configure("P.TButton", font=FONTE)
    st.configure("Primario.TButton", font=("Segoe UI", 10, "bold"))
    return st


class Rolavel(tk.Frame):
    """Área com barra de rolagem; coloque os widgets em `.dentro`."""

    def __init__(s, pai, **kw):
        super().__init__(pai, bg=CARTAO, **kw)
        s.cv = tk.Canvas(s, bg=CARTAO, highlightthickness=0)
        s.barra = ttk.Scrollbar(s, orient="vertical", command=s.cv.yview)
        s.dentro = tk.Frame(s.cv, bg=CARTAO, padx=22, pady=16)
        s._id = s.cv.create_window(0, 0, window=s.dentro, anchor="nw")
        s.cv.configure(yscrollcommand=s.barra.set)
        s.cv.pack(side="left", fill="both", expand=True)
        s.barra.pack(side="right", fill="y")
        s.dentro.bind("<Configure>", lambda e: s.cv.configure(scrollregion=s.cv.bbox("all")))
        s.cv.bind("<Configure>", lambda e: s.cv.itemconfigure(s._id, width=e.width))
        s.bind("<Enter>", lambda e: s.bind_all("<MouseWheel>", s._roda))
        s.bind("<Leave>", lambda e: s.unbind_all("<MouseWheel>"))

    def _roda(s, e):
        if s.dentro.winfo_height() > s.cv.winfo_height():
            s.cv.yview_scroll(int(-e.delta / 120), "units")

    def topo(s):
        s.cv.yview_moveto(0)


def titulo(pai, texto, sub=None):
    ttk.Label(pai, text=texto, style="Titulo.TLabel").pack(anchor="w")
    if sub:
        ttk.Label(pai, text=sub, style="Dica.TLabel", wraplength=600, justify="left").pack(anchor="w", pady=(2, 6))


def secao(pai, texto):
    ttk.Label(pai, text=texto, style="Secao.TLabel").pack(anchor="w", pady=(14, 4))


def dica(pai, texto, recuo=24):
    ttk.Label(pai, text=texto, style="Dica.TLabel", wraplength=560, justify="left").pack(anchor="w", padx=(recuo, 0))


def check(pai, texto, var, comando=None, dica_txt=None):
    ttk.Checkbutton(pai, text=texto, variable=var, style="P.TCheckbutton",
                    command=comando).pack(anchor="w", pady=(3, 0))
    if dica_txt:
        dica(pai, dica_txt)


def selo(pai, texto, cor, bg=CARTAO):
    """Bolinha colorida + texto (estado de conexão)."""
    f = tk.Frame(pai, bg=bg)
    tk.Label(f, text="●", fg=cor, bg=bg, font=("Segoe UI", 10)).pack(side="left")
    lbl = tk.Label(f, text=texto, fg=cor if cor != CINZA_CLARO else CINZA, bg=bg, font=("Segoe UI", 9, "bold"))
    lbl.pack(side="left", padx=(2, 0))
    f.lbl = lbl
    return f


def linha(pai, pady=(10, 10)):
    tk.Frame(pai, bg=BORDA, height=1).pack(fill="x", pady=pady)


def quando(ts):
    """'agora há pouco', 'há 3 min', 'às 14:05'."""
    import datetime
    import time
    if not ts:
        return "nunca"
    d = time.time() - ts
    if d < 20:
        return "agora há pouco"
    if d < 3600:
        return f"há {int(d // 60) or 1} min"
    t = datetime.datetime.fromtimestamp(ts)
    hoje = datetime.date.today()
    return f"às {t:%H:%M}" if t.date() == hoje else f"{t:%d/%m %H:%M}"


class Pagina:
    """Base das páginas da Central: cria a área com rolagem; as filhas montam em construir()."""

    def __init__(s, central, pai, *args):
        s.c = central
        s.pet = central.pet
        s.comp = central.comp
        s.quadro = Rolavel(pai)
        s.f = s.quadro.dentro
        s.construir(*args)

    def construir(s, *args):
        pass

    def atualizar(s):
        pass
