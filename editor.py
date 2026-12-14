"""Janela para editar a aparência do bichinho, com prévia animada."""

import random
import time
import tkinter as tk
from tkinter import colorchooser, ttk

import aparencia as apc

FUNDO = "#F7F3FF"
FONTE = ("Segoe UI", 10)


class Editor:
    def __init__(self, root, ap, escala, ao_mudar, ao_salvar, ao_fechar, icone=None):
        """ao_mudar(ap, escala): aplica ao vivo; ao_salvar(ap, escala): grava; ao_fechar(): janela fechou."""
        self.original = (dict(ap), escala)
        self.ap = dict(ap)
        self.ao_mudar, self.ao_salvar, self.ao_fechar = ao_mudar, ao_salvar, ao_fechar
        self.t0 = time.monotonic()
        self.prox_piscada = self.t0 + 2

        w = self.win = tk.Toplevel(root)
        w.title(f"Editar {ap['nome']}")
        w.configure(bg=FUNDO)
        w.resizable(False, False)
        if icone:
            try:
                w.iconbitmap(icone)
            except tk.TclError:
                pass
        w.protocol("WM_DELETE_WINDOW", self.cancelar)

        st = ttk.Style(w)
        st.configure("TLabel", background=FUNDO, font=FONTE)
        st.configure("TCheckbutton", background=FUNDO, font=FONTE)
        st.configure("TButton", font=FONTE)
        st.configure("Titulo.TLabel", font=("Segoe UI", 13, "bold"), background=FUNDO)

        # prévia
        esq = tk.Frame(w, bg=FUNDO)
        esq.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="n")
        self.cv = tk.Canvas(esq, width=260, height=260, bg="#FFFFFF", highlightthickness=1,
                            highlightbackground="#DDD3F5")
        self.cv.pack()
        self.andando = tk.BooleanVar(value=False)
        ttk.Checkbutton(esq, text="Prévia andando", variable=self.andando).pack(pady=(8, 0))

        # controles
        d = tk.Frame(w, bg=FUNDO)
        d.grid(row=0, column=1, padx=(8, 16), pady=16, sticky="n")
        ttk.Label(d, text="Aparência do bichinho", style="Titulo.TLabel").grid(row=0, column=0, columnspan=2,
                                                                                sticky="w", pady=(0, 8))
        r = 1

        ttk.Label(d, text="Nome").grid(row=r, column=0, sticky="w", pady=3)
        self.v_nome = tk.StringVar(value=self.ap["nome"])
        ttk.Entry(d, textvariable=self.v_nome, width=22, font=FONTE).grid(row=r, column=1, sticky="w")
        self.v_nome.trace_add("write", lambda *_: self.mudou())
        r += 1

        ttk.Label(d, text="Cor").grid(row=r, column=0, sticky="nw", pady=3)
        cores = tk.Frame(d, bg=FUNDO)
        cores.grid(row=r, column=1, sticky="w")
        for i, c in enumerate(apc.CORES_SUGERIDAS):
            b = tk.Button(cores, bg=c, activebackground=c, width=2, relief="flat", bd=0, cursor="hand2",
                          command=lambda c=c: self.set("cor", c))
            b.grid(row=i // 6, column=i % 6, padx=2, pady=2, ipady=2)
        ttk.Button(cores, text="Outra cor...", command=lambda: self.escolher_cor("cor")).grid(
            row=2, column=0, columnspan=6, sticky="w", pady=(4, 0))
        r += 1

        self.combos = {}
        for chave, rotulo in (("orelhas", "Orelhas"), ("olhos", "Olhos"), ("chapeu", "Na cabeça"),
                              ("rabo", "Rabo")):
            ttk.Label(d, text=rotulo).grid(row=r, column=0, sticky="w", pady=3)
            nomes = [n for _, n in apc.OPCOES[chave]]
            cb = ttk.Combobox(d, values=nomes, state="readonly", width=20, font=FONTE)
            cb.grid(row=r, column=1, sticky="w")
            cb.bind("<<ComboboxSelected>>", lambda e, k=chave: self.combo_mudou(k))
            self.combos[chave] = cb
            r += 1

        cores2 = tk.Frame(d, bg=FUNDO)
        cores2.grid(row=r, column=1, sticky="w", pady=(4, 2))
        self.b_cor_chapeu = tk.Button(cores2, text="Cor do acessório", font=("Segoe UI", 9), relief="groove",
                                      command=lambda: self.escolher_cor("cor_chapeu"))
        self.b_cor_chapeu.pack(side="left", padx=(0, 6))
        self.b_cor_boch = tk.Button(cores2, text="Cor das bochechas", font=("Segoe UI", 9), relief="groove",
                                    command=lambda: self.escolher_cor("cor_bochecha"))
        self.b_cor_boch.pack(side="left")
        r += 1

        checks = tk.Frame(d, bg=FUNDO)
        checks.grid(row=r, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self.v_bool = {}
        for chave, rotulo in (("bochechas", "Bochechas"), ("barriga", "Barriguinha"), ("contorno", "Contorno")):
            v = tk.BooleanVar(value=self.ap[chave])
            ttk.Checkbutton(checks, text=rotulo, variable=v, command=lambda k=chave: self.check_mudou(k)).pack(
                side="left", padx=(0, 12))
            self.v_bool[chave] = v
        r += 1

        ttk.Label(d, text="Tamanho").grid(row=r, column=0, sticky="w", pady=3)
        self.v_escala = tk.IntVar(value=escala)
        tk.Scale(d, from_=2, to=8, orient="horizontal", variable=self.v_escala, length=170, bg=FUNDO,
                 highlightthickness=0, showvalue=True, command=lambda *_: self.mudou()).grid(row=r, column=1,
                                                                                            sticky="w")
        r += 1

        bts = tk.Frame(d, bg=FUNDO)
        bts.grid(row=r, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(bts, text="Surpresa!", command=self.surpresa).pack(side="left")
        ttk.Button(bts, text="Padrão", command=self.padrao).pack(side="left", padx=6)
        ttk.Button(bts, text="Salvar", command=self.salvar).pack(side="right")
        ttk.Button(bts, text="Cancelar", command=self.cancelar).pack(side="right", padx=6)

        self.sincronizar_controles()
        w.update_idletasks()
        x = (w.winfo_screenwidth() - w.winfo_reqwidth()) // 2
        y = (w.winfo_screenheight() - w.winfo_reqheight()) // 3
        w.geometry(f"+{x}+{y}")
        w.lift()
        w.focus_force()
        self.animar()

    # ---------- estado ----------
    def sincronizar_controles(self):
        for k, cb in self.combos.items():
            cb.set(dict(apc.OPCOES[k])[self.ap[k]])
        for k, v in self.v_bool.items():
            v.set(self.ap[k])
        if self.v_nome.get() != self.ap["nome"]:
            self.v_nome.set(self.ap["nome"])
        self.b_cor_chapeu.configure(bg=self.ap["cor_chapeu"])
        self.b_cor_boch.configure(bg=self.ap["cor_bochecha"])

    def mudou(self):
        nome = self.v_nome.get().strip()
        if nome:
            self.ap["nome"] = nome[:16]
        self.ap = apc.validar(self.ap)
        self.win.title(f"Editar {self.ap['nome']}")
        self.ao_mudar(dict(self.ap), self.v_escala.get())

    def set(self, k, v):
        self.ap[k] = v
        self.sincronizar_controles()
        self.mudou()

    def combo_mudou(self, k):
        rotulo = self.combos[k].get()
        for chave, nome in apc.OPCOES[k]:
            if nome == rotulo:
                self.set(k, chave)

    def check_mudou(self, k):
        self.set(k, bool(self.v_bool[k].get()))

    def escolher_cor(self, k):
        cor = colorchooser.askcolor(color=self.ap[k], parent=self.win, title="Escolha uma cor")[1]
        if cor:
            self.set(k, cor.upper())

    def surpresa(self):
        for k, ops in apc.OPCOES.items():
            self.ap[k] = random.choice(ops)[0]
        self.ap["cor"] = random.choice(apc.CORES_SUGERIDAS)
        self.ap["cor_chapeu"] = random.choice(["#FF4D79", "#4D96FF", "#FFD93D", "#6BCB77", "#C77DFF", "#FF8A65"])
        self.sincronizar_controles()
        self.mudou()

    def padrao(self):
        nome = self.ap["nome"]
        self.ap = dict(apc.PADRAO, nome=nome)
        self.v_escala.set(3)
        self.sincronizar_controles()
        self.mudou()

    def salvar(self):
        self.mudou()
        self.ao_salvar(dict(self.ap), self.v_escala.get())
        self.fechar()

    def cancelar(self):
        ap, esc = self.original
        self.ao_mudar(ap, esc)
        self.fechar()

    def fechar(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.ao_fechar()

    def mostrar(self):
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    # ---------- prévia ----------
    def animar(self):
        if not self.win.winfo_exists():
            return
        cv = self.cv
        cv.delete("all")
        now = time.monotonic()
        t = now - self.t0
        S = 9
        topo = apc.topo(self.ap)
        alt = (apc.H - topo) * S
        x0 = (260 - apc.W * S) / 2
        y0 = (260 - alt) / 2 - topo * S + 8
        chao = y0 + apc.H * S
        # chão e sombra
        cv.create_rectangle(0, chao, 260, 260, fill="#EEE8FB", outline="")
        cv.create_oval(x0 + 1.5 * S, chao - 4, x0 + (apc.W - 1.5) * S, chao + 6, fill="#DCD3F2", outline="")

        andando = self.andando.get()
        yoff = 0 if andando else (-3 if int(t * 2) % 4 == 0 else 0)  # pulinho de vez em quando
        if now > self.prox_piscada:
            self.prox_piscada = now + random.uniform(2, 4.5)
            self.piscar_ate = now + 0.14
        piscando = now < getattr(self, "piscar_ate", 0)

        # olhinhos seguem o mouse
        px, py = self.win.winfo_pointerx() - cv.winfo_rootx(), self.win.winfo_pointery() - cv.winfo_rooty()
        lx = 1 if px > x0 + 10 * S else (-1 if px < x0 + 4 * S else 0)
        ly = -1 if py < y0 + 2 * S else 0
        facing = 1
        if andando:
            facing = 1 if int(t / 2.5) % 2 == 0 else -1
            lx = 0

        apc.desenhar(lambda a, b, c, d_, cor: cv.create_rectangle(a, b, c, d_, fill=cor, outline=""),
                     x0, y0, S, self.ap, facing=facing, yoff=yoff,
                     walk_phase=(int(t * 6) % 2) if andando else None,
                     look=(lx, ly), blink=piscando)
        cv.create_text(130, 246, text=self.ap["nome"], font=("Segoe UI", 11, "bold"), fill="#5B4B8A")
        self.win.after(50, self.animar)
