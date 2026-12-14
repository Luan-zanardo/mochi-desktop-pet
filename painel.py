"""Janela de Configurações do bichinho (abre ao clicar no ícone da bandeja).

Tudo aqui vale na hora: as caixinhas estão ligadas direto nas variáveis do bichinho,
que salvam sozinhas no bitu_config.json.
"""
import os
import time
import tkinter as tk
from tkinter import ttk

import aparencia as apc

FUNDO = "#F7F3FF"
CARTAO = "#FFFFFF"
ROXO = "#5B4B8A"
CINZA = "#77708A"
FONTE = ("Segoe UI", 10)
VERSAO = "2.0"


class Painel(tk.Toplevel):
    def __init__(s, root, pet, icone=None, aba=None):
        super().__init__(root)
        s.pet = pet
        s.title(f"{pet.nome} - Configurações")
        s.configure(bg=FUNDO)
        s.resizable(False, False)
        if icone:
            try:
                s.iconbitmap(icone)
            except tk.TclError:
                pass
        s.protocol("WM_DELETE_WINDOW", s.destroy)
        s.t0 = time.monotonic()
        s.prox_piscada = s.t0 + 2

        st = ttk.Style(s)
        st.configure("P.TNotebook", background=FUNDO, borderwidth=0)
        st.configure("P.TNotebook.Tab", font=("Segoe UI", 10), padding=(14, 6))
        st.configure("P.TFrame", background=CARTAO)
        st.configure("P.TCheckbutton", background=CARTAO, font=FONTE)
        st.configure("P.TRadiobutton", background=CARTAO, font=FONTE)
        st.configure("P.TLabel", background=CARTAO, font=FONTE)
        st.configure("Dica.TLabel", background=CARTAO, font=("Segoe UI", 8), foreground=CINZA)
        st.configure("Secao.TLabel", background=CARTAO, font=("Segoe UI", 10, "bold"), foreground=ROXO)
        st.configure("P.TButton", font=FONTE)

        # ---------- cabeçalho com o bichinho ----------
        cab = tk.Frame(s, bg=ROXO)
        cab.pack(fill="x")
        s.cv = tk.Canvas(cab, width=110, height=96, bg=ROXO, highlightthickness=0)
        s.cv.pack(side="left", padx=(16, 6), pady=10)
        txt = tk.Frame(cab, bg=ROXO)
        txt.pack(side="left", fill="y", pady=12)
        s.l_nome = tk.Label(txt, text=pet.nome, font=("Segoe UI", 18, "bold"), fg="#FFFFFF", bg=ROXO)
        s.l_nome.pack(anchor="w")
        s.l_estado = tk.Label(txt, text="", font=("Segoe UI", 10), fg="#E4DCFF", bg=ROXO)
        s.l_estado.pack(anchor="w")
        bts = tk.Frame(txt, bg=ROXO)
        bts.pack(anchor="w", pady=(8, 0))
        s.b_sumir = ttk.Menubutton(bts, text="Sumir por um tempo")
        s.m_sumir = tk.Menu(s.b_sumir, tearoff=0)
        for rot, mins in (("5 minutos", 5), ("15 minutos", 15), ("30 minutos", 30), ("1 hora", 60),
                          ("2 horas", 120), ("Até eu chamar", None)):
            s.m_sumir.add_command(label=rot, command=lambda m=mins: s.pet.sumir(m))
        s.b_sumir["menu"] = s.m_sumir
        s.b_aparecer = ttk.Button(bts, text="Aparecer agora", command=pet.aparecer)
        ttk.Button(bts, text="Editar aparência...", command=pet.abrir_editor).pack(side="left", padx=(0, 6))

        # ---------- abas ----------
        s.nb = ttk.Notebook(s, style="P.TNotebook")
        s.nb.pack(fill="both", expand=True, padx=12, pady=12)
        s.abas = {}
        s._aba_geral()
        s._aba_comportamento()
        s._aba_rede()
        s._aba_jira()
        s._aba_sobre()

        rod = tk.Frame(s, bg=FUNDO)
        rod.pack(fill="x", padx=12, pady=(0, 12))
        tk.Label(rod, text="As mudanças valem na hora e ficam salvas.", font=("Segoe UI", 8), fg=CINZA,
                 bg=FUNDO).pack(side="left")
        ttk.Button(rod, text="Fechar", command=s.destroy).pack(side="right")

        s.mostrar(aba)
        s._animar()

    # ---------- utilidades ----------
    def _nova_aba(s, chave, titulo):
        f = ttk.Frame(s.nb, style="P.TFrame", padding=(18, 14))
        s.nb.add(f, text=titulo)
        s.abas[chave] = f
        return f

    def _secao(s, f, texto):
        ttk.Label(f, text=texto, style="Secao.TLabel").pack(anchor="w", pady=(10, 4))

    def _opcao(s, f, chave_ou_var, texto, dica=None):
        var = s.pet.op[chave_ou_var] if isinstance(chave_ou_var, str) else chave_ou_var
        ttk.Checkbutton(f, text=texto, variable=var, style="P.TCheckbutton").pack(anchor="w", pady=(2, 0))
        if dica:
            ttk.Label(f, text=dica, style="Dica.TLabel").pack(anchor="w", padx=(24, 0))

    def mostrar(s, aba=None):
        if aba in s.abas:
            s.nb.select(s.abas[aba])
        s.deiconify()
        s.lift()
        s.attributes("-topmost", True)
        s.after(200, lambda: s.winfo_exists() and s.attributes("-topmost", False))
        s.focus_force()
        if not getattr(s, "_posicionada", False):
            s._posicionada = True
            s.update_idletasks()
            x = s.winfo_screenwidth() - s.winfo_reqwidth() - 30
            y = s.winfo_screenheight() - s.winfo_reqheight() - 90
            s.geometry(f"+{max(0, x)}+{max(0, y)}")

    # ---------- abas ----------
    def _aba_geral(s):
        f = s._nova_aba("geral", "Geral")
        p = s.pet
        s._secao(f, "No dia a dia")
        s._opcao(f, "parado", "Ficar paradinho", "Ele não anda nem faz loucuras sozinho; só acompanha o mouse.")
        s._opcao(f, "silencioso", "Modo silencioso", "Não fala nada sozinho (os avisos do Jira também ficam quietos).")
        s._opcao(f, "tela_cheia", "Esconder quando um programa estiver em tela cheia",
                 "Vídeos, apresentações e jogos ficam livres dele.")
        s._secao(f, "Windows")
        s.v_inicio = tk.BooleanVar(value=p.inicia_com_windows())
        ttk.Checkbutton(f, text="Abrir junto com o Windows", variable=s.v_inicio, style="P.TCheckbutton",
                        command=s._mudou_inicio).pack(anchor="w", pady=(2, 0))
        s.l_inicio = ttk.Label(f, text="Cria um atalho na pasta Inicializar do seu usuário.", style="Dica.TLabel")
        s.l_inicio.pack(anchor="w", padx=(24, 0))

    def _mudou_inicio(s):
        ok = s.pet.definir_inicio_windows(s.v_inicio.get())
        real = s.pet.inicia_com_windows()
        s.v_inicio.set(real)
        if not ok:
            s.l_inicio.configure(text="Não consegui criar o atalho. Tente de novo ou crie manualmente.")
        else:
            s.l_inicio.configure(text="Pronto! Ele vai abrir quando você entrar no Windows." if real
                                 else "Ok, ele não abre mais sozinho.")

    def _aba_comportamento(s):
        f = s._nova_aba("comportamento", "Comportamento")
        s._secao(f, "Comentários")
        s._opcao(f, "comentar_apps", "Comentar os programas que você usa", "Excel, DBeaver, Power BI, navegador...")
        s._opcao(f, "comentar_atividade", "Reagir à digitação rápida, ao mouse chacoalhando e ao Ctrl+C",
                 "Ele só percebe que algo aconteceu: nunca lê teclas nem o que foi copiado.")
        s._opcao(f, "comentar_horario", "Lembretes de horário", "Almoço, café da tarde, fim do expediente, sextou.")
        s._secao(f, "Jeitinho")
        s._opcao(f, "dormir", "Tirar um cochilo quando o PC fica parado")
        s._opcao(f, "loucuras", "Loucuras automáticas", "Bazuca, OVNI, meteoro, ninja... (pelo menu sempre dá).")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", padx=(24, 0), pady=(4, 0))
        ttk.Label(lin, text="Frequência:", style="P.TLabel").pack(side="left", padx=(0, 8))
        for val, rot in (("pouca", "De vez em nunca"), ("normal", "Normal"), ("muita", "Caos total")):
            ttk.Radiobutton(lin, text=rot, value=val, variable=s.pet.op["frequencia"],
                            style="P.TRadiobutton").pack(side="left", padx=(0, 10))

    def _aba_rede(s):
        f = s._nova_aba("rede", "Rede e amigos")
        p = s.pet
        s.l_rede = ttk.Label(f, text="", style="P.TLabel", wraplength=430, justify="left")
        s.l_rede.pack(anchor="w", pady=(4, 0))
        s._secao(f, "Visitas")
        s._opcao(f, "visitas", "Aceitar visitas e convites", "Os bichinhos dos amigos podem vir passear na sua tela.")
        s._opcao(f, "passear", "Passear sozinho pelos PCs dos amigos")
        s._opcao(f, "brincar_visitas", "Brincar sozinho com as visitas", "Abraço, corrida, dança, pega-pega...")
        s._secao(f, "Brincadeiras")
        s._opcao(f, "efeitos_amigos", "Receber festa, foguetes, bolas e reações dos amigos")
        ttk.Label(f, text="Recados e esconde-esconde ficam no menu do botão direito → Brincadeiras em rede.",
                  style="Dica.TLabel").pack(anchor="w", pady=(8, 0))

    def _aba_jira(s):
        f = s._nova_aba("jira", "Jira")
        p = s.pet
        s.l_jira = ttk.Label(f, text="", style="P.TLabel", wraplength=430, justify="left")
        s.l_jira.pack(anchor="w", pady=(4, 8))
        ttk.Checkbutton(f, text="Lembrar das tarefas de vez em quando", variable=p.jira_lemb,
                        style="P.TCheckbutton", command=p.mudou_lembretes).pack(anchor="w")
        ttk.Label(f, text="Só aparecem tarefas atribuídas a você. O token fica no cofre do Windows.",
                  style="Dica.TLabel").pack(anchor="w", padx=(24, 0))
        b = ttk.Frame(f, style="P.TFrame")
        b.pack(anchor="w", pady=(14, 0))
        s.b_jira = ttk.Button(b, text="Conectar ao Jira...", command=p.abrir_config_jira)
        s.b_jira.pack(side="left", padx=(0, 8))
        s.b_tarefas = ttk.Button(b, text="Ver minhas tarefas...", command=p.abrir_quadro)
        s.b_tarefas.pack(side="left")

    def _aba_sobre(s):
        f = s._nova_aba("sobre", "Sobre")
        ttk.Label(f, text=f"Bichinho de tela  ·  versão {VERSAO}", style="Secao.TLabel").pack(anchor="w", pady=(6, 4))
        ttk.Label(f, text="Um pet que mora na sua tela, comenta o que você faz, visita os PCs dos amigos\n"
                          "e de vez em quando saca uma bazuca.", style="P.TLabel", justify="left").pack(anchor="w")
        s._secao(f, "Atalhos")
        for t in ("Clique: ele reage  ·  Arrastar: pega e arremessa",
                  "Duplo clique: loucura aleatória  ·  Botão direito: menu",
                  "Ícone da bandeja: clique abre esta janela, botão direito abre o menu"):
            ttk.Label(f, text=t, style="P.TLabel").pack(anchor="w")
        s._secao(f, "Arquivos")
        pasta = os.path.dirname(os.path.abspath(__file__))
        ttk.Label(f, text=pasta, style="Dica.TLabel").pack(anchor="w")
        ttk.Button(f, text="Abrir a pasta", command=lambda: os.startfile(pasta)).pack(anchor="w", pady=(6, 0))

    # ---------- animação e estado ----------
    def _atualizar_estado(s):
        p = s.pet
        s.l_nome.configure(text=p.nome)
        s.title(f"{p.nome} - Configurações")
        if p.oculto:
            m = p.minutos_oculto()
            est = f"Escondido · volta em {m} min" if m else "Escondido até você chamar"
        elif p.present:
            est = "Paradinho na sua tela" if p.parado.get() else "Passeando na sua tela"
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
        # rede
        if not p.net:
            rede = "Rede desligada (a porta UDP está ocupada ou bloqueada)."
        else:
            vivos = p.vivos()
            nomes = ", ".join(sorted(v["nome"] for v in vivos.values())) or "nenhum ainda"
            rede = f"Este PC: {p.nome_pc}  ·  porta UDP {p.net.porta}\nPCs encontrados: {nomes}"
        s.l_rede.configure(text=rede)
        # jira
        s.l_jira.configure(text=p.jira.status())
        s.b_jira.configure(text="Configurar Jira..." if p.jira.configurado else "Conectar ao Jira...")
        s.b_tarefas.configure(state="normal" if p.jira.configurado else "disabled")

    def _animar(s):
        if not s.winfo_exists():
            return
        try:
            s._atualizar_estado()
            s._desenhar()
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
        pulo = -abs(((agora - s.t0) * 2.2) % 2 - 1) * 4 if not s.pet.oculto else 0
        cv.create_oval(x0 + 6, 96 - 9, x0 + apc.W * S - 6, 96 - 3, fill="#4A3B78", outline="")
        if s.pet.oculto:
            cv.create_text(55, 48, text="zzz...", font=("Segoe UI", 12, "bold"), fill="#E4DCFF")
            return
        apc.desenhar(lambda a, b, c, d, cor: cv.create_rectangle(a, b, c, d, fill=cor, outline=""),
                     x0, y0 + pulo, S, s.pet.ap, facing=1, blink=piscando, eyes="happy" if pulo < -3.5 else "normal")
