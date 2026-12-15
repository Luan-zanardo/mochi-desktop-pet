"""Catálogo de plugins (busca, filtro por categoria, estado) e a página de cada plugin."""
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from companion import contrato as ct

from . import base as b


def _rotulo_estado(estado, msg):
    if msg and len(msg) > 70:
        msg = msg[:67] + "..."
    return ct.NOME_ESTADO.get(estado, estado) + (f" · {msg}" if msg and estado != ct.PLANEJADO else "")


class Catalogo(b.Pagina):
    def construir(s):
        f = s.f
        b.titulo(f, "Plugins e integrações",
                 "Conecte serviços para o mascote avisar, lembrar e reagir. Cada plugin liga e desliga sozinho, "
                 "e nada roda em segundo plano quando ele está desligado.")
        if not s.comp:
            ttk.Label(f, text="As integrações não carregaram. Veja o ajudante.log.", style="P.TLabel").pack(anchor="w")
            return
        barra = ttk.Frame(f, style="P.TFrame")
        barra.pack(fill="x", pady=(8, 4))
        ttk.Label(barra, text="🔎", style="P.TLabel").pack(side="left")
        s.busca = tk.StringVar()
        e = ttk.Entry(barra, textvariable=s.busca, width=28)
        e.pack(side="left", padx=(4, 12))
        ttk.Label(barra, text="Categoria:", style="P.TLabel").pack(side="left")
        s.cats = [("", "Todas")] + ct.CATEGORIAS
        s.cat = ttk.Combobox(barra, state="readonly", width=24, values=[n for _, n in s.cats])
        s.cat.current(0)
        s.cat.pack(side="left", padx=(4, 12))
        s.ver_planejados = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Em desenvolvimento", variable=s.ver_planejados, style="P.TCheckbutton",
                        command=s.montar).pack(side="left")
        s.busca.trace_add("write", lambda *_: s.montar())
        s.cat.bind("<<ComboboxSelected>>", lambda e: s.montar())
        s.g_ligado = tk.BooleanVar(value=bool(s.comp.config.g("ligado")))
        b.check(f, "Integrações ligadas (desmarque para desligar todas de uma vez)", s.g_ligado,
                lambda: s.comp.config.set_g("ligado", s.g_ligado.get()))
        s.resumo = ttk.Label(f, text="", style="Dica.TLabel")
        s.resumo.pack(anchor="w", pady=(4, 0))
        s.lista = tk.Frame(f, bg=b.CARTAO)
        s.lista.pack(fill="x", pady=(4, 0))
        s.selos = {}
        s.montar()

    def _filtrados(s):
        cat = s.cats[s.cat.current()][0] if s.cat.current() >= 0 else ""
        termo = s.busca.get().strip().lower()
        g = s.comp.plugins
        saida = []
        for pid, cls in sorted(s.comp.catalogo.items(), key=lambda kv: kv[1].nome.lower()):
            if cat and cls.categoria != cat:
                continue
            if termo and termo not in f"{cls.nome} {cls.descricao} {ct.NOME_CATEGORIA.get(cls.categoria, '')}".lower():
                continue
            if g.planejado(pid) and not s.ver_planejados.get():
                continue
            saida.append(pid)
        return saida

    def montar(s):
        for w in s.lista.winfo_children():
            w.destroy()
        s.selos = {}
        g, cfg = s.comp.plugins, s.comp.config
        pids = s._filtrados()
        grupos = [("Ligados", [p for p in pids if not g.planejado(p) and cfg.plugin_ativo(p)]),
                  ("Disponíveis", [p for p in pids if not g.planejado(p) and not cfg.plugin_ativo(p)]),
                  ("Em desenvolvimento", [p for p in pids if g.planejado(p)])]
        for nome, itens in grupos:
            if not itens:
                continue
            b.secao(s.lista, f"{nome} ({len(itens)})")
            for pid in itens:
                s._cartao(pid)
        if not pids:
            ttk.Label(s.lista, text="Nada encontrado com esse filtro.", style="P.TLabel").pack(anchor="w", pady=10)
        s.atualizar()

    def _cartao(s, pid):
        cls = s.comp.catalogo[pid]
        g, cfg = s.comp.plugins, s.comp.config
        card = tk.Frame(s.lista, bg=b.CARTAO, highlightthickness=1, highlightbackground=b.BORDA, padx=12, pady=8)
        card.pack(fill="x", pady=3)
        tk.Label(card, text=cls.icone, bg=b.CARTAO, font=("Segoe UI Emoji", 20)).pack(side="left", padx=(0, 10))
        meio = tk.Frame(card, bg=b.CARTAO)
        meio.pack(side="left", fill="x", expand=True)
        tk.Label(meio, text=cls.nome, bg=b.CARTAO, fg=b.ROXO_ESCURO, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(meio, text=f"{ct.NOME_CATEGORIA.get(cls.categoria, '')} · {cls.descricao}", bg=b.CARTAO, fg=b.CINZA,
                 font=("Segoe UI", 9), wraplength=420, justify="left").pack(anchor="w")
        selo = b.selo(meio, "", b.CINZA_CLARO)
        selo.pack(anchor="w", pady=(2, 0))
        s.selos[pid] = selo
        dir_ = tk.Frame(card, bg=b.CARTAO)
        dir_.pack(side="right")
        if g.planejado(pid):
            ttk.Button(dir_, text="Ver análise", command=lambda: s.c.ir("plugin", pid)).pack()
            return
        ttk.Button(dir_, text="Configurar", command=lambda: s.c.ir("plugin", pid)).pack(fill="x")
        ligado = cfg.plugin_ativo(pid)
        ttk.Button(dir_, text="Desligar" if ligado else "Ligar",
                   command=lambda: (cfg.set_plugin_ativo(pid, not ligado), s.montar())).pack(fill="x", pady=(4, 0))

    def atualizar(s):
        if not s.comp:
            return
        g, cfg = s.comp.plugins, s.comp.config
        for pid, selo in list(s.selos.items()):
            est, msg = g.estado(pid)
            cls = s.comp.catalogo[pid]
            txt = _rotulo_estado(est, msg)
            if cls.multi_conta and not g.planejado(pid):
                n = len(cfg.contas(pid))
                txt += f" · {n} conta{'s' if n != 1 else ''}"
            if getattr(cls, "fase", ""):
                txt += f" · {cls.fase}"
            try:
                selo.lbl.configure(text=txt, fg=b.COR_ESTADO.get(est, b.CINZA) if est != ct.DESLIGADO else b.CINZA)
                selo.winfo_children()[0].configure(fg=b.COR_ESTADO.get(est, b.CINZA))
            except tk.TclError:
                pass
        ligados = [p for p in s.comp.catalogo if not g.planejado(p) and cfg.plugin_ativo(p)]
        erros = [p for p in ligados if g.estado(p)[0] == ct.ERRO]
        contas = sum(len(cfg.contas(p)) for p in s.comp.catalogo)
        plan = sum(1 for p in s.comp.catalogo if g.planejado(p))
        s.resumo.configure(text=f"{len(ligados)} ligado(s) · {contas} conta(s) conectada(s) · {plan} em desenvolvimento"
                                + (f" · ⚠ {len(erros)} com erro" if erros else ""))
        if s.g_ligado.get() != bool(cfg.g("ligado")):
            s.g_ligado.set(bool(cfg.g("ligado")))


class DetalhePlugin(b.Pagina):
    def construir(s, pid):
        s.pid = pid
        f = s.f
        comp = s.comp
        cls = comp.catalogo[pid]
        s.cls = cls
        s.plugin = comp.plugins.instancias[pid]
        cfg = comp.config
        volta = tk.Label(f, text="← Plugins e integrações", fg=b.AZUL, bg=b.CARTAO, cursor="hand2",
                         font=("Segoe UI", 9))
        volta.pack(anchor="w")
        volta.bind("<Button-1>", lambda e: s.c.ir("plugins"))
        topo = tk.Frame(f, bg=b.CARTAO)
        topo.pack(fill="x", pady=(6, 0))
        tk.Label(topo, text=cls.icone, bg=b.CARTAO, font=("Segoe UI Emoji", 28)).pack(side="left", padx=(0, 12))
        t = tk.Frame(topo, bg=b.CARTAO)
        t.pack(side="left")
        tk.Label(t, text=cls.nome, bg=b.CARTAO, fg=b.ROXO_ESCURO, font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(t, text=f"{ct.NOME_CATEGORIA.get(cls.categoria, '')} · versão {cls.versao}", bg=b.CARTAO, fg=b.CINZA,
                 font=("Segoe UI", 9)).pack(anchor="w")
        s.selo = b.selo(t, "", b.CINZA_CLARO)
        s.selo.pack(anchor="w", pady=(2, 0))
        ttk.Label(f, text=cls.descricao, style="P.TLabel", wraplength=600, justify="left").pack(anchor="w", pady=(10, 0))

        if comp.plugins.planejado(pid):
            s._analise(planejado=True)
            return

        b.secao(f, "Ligar e notificar")
        s.v_ativo = tk.BooleanVar(value=cfg.plugin_ativo(pid))
        b.check(f, "Plugin ligado", s.v_ativo, lambda: cfg.set_plugin_ativo(pid, s.v_ativo.get()))
        if cls.eventos:
            s.v_notif = tk.BooleanVar(value=cfg.plugin_notifica(pid))
            b.check(f, "Mostrar as notificações deste plugin", s.v_notif,
                    lambda: cfg.set_plugin_notifica(pid, s.v_notif.get()),
                    "Desligado: ele continua funcionando (ex.: dançar), só não manda avisos.")
        botoes = s.plugin.botoes(comp.mascote, cfg) if comp.mascote else []
        if botoes:
            lin = ttk.Frame(f, style="P.TFrame")
            lin.pack(anchor="w", pady=(10, 0))
            for rot, fn in botoes:
                ttk.Button(lin, text=rot, command=fn).pack(side="left", padx=(0, 6))

        if cls.opcoes:
            b.secao(f, "Configurações")
            for o in cls.opcoes:
                s._widget_opcao(o)

        if cls.multi_conta:
            s._contas()
        s._analise(planejado=False)
        b.secao(f, "Dados")
        ttk.Button(f, text="Apagar todos os dados deste plugin...", command=s._apagar).pack(anchor="w")
        b.dica(f, "Desliga o plugin, desconecta as contas e apaga configurações e senhas/tokens guardados.", 0)

    # ---------- partes ----------
    def _analise(s, planejado):
        f, cls = s.f, s.cls
        if planejado:
            b.secao(f, "Situação")
            ttk.Label(f, text=f"Ainda não implementado ({cls.fase}). Por isso não há botão de conectar.",
                      style="P.TLabel", wraplength=600).pack(anchor="w")
        if cls.permissoes:
            b.secao(f, "O que ele acessa")
            for p in cls.permissoes:
                ttk.Label(f, text=f"•  {p}", style="P.TLabel", wraplength=580, justify="left").pack(anchor="w")
        if cls.requisitos:
            b.secao(f, "O que você precisa configurar")
            ttk.Label(f, text=cls.requisitos, style="P.TLabel", wraplength=600, justify="left").pack(anchor="w")
        if cls.limitacoes:
            b.secao(f, "Limitações do serviço")
            ttk.Label(f, text=cls.limitacoes, style="P.TLabel", wraplength=600, justify="left").pack(anchor="w")
        if cls.documentacao:
            lk = tk.Label(f, text="Documentação oficial ↗", fg=b.AZUL, bg=b.CARTAO, cursor="hand2", font=("Segoe UI", 9))
            lk.pack(anchor="w", pady=(10, 0))
            lk.bind("<Button-1>", lambda e: webbrowser.open(cls.documentacao))

    def _widget_opcao(s, o):
        f, cfg, pid = s.f, s.comp.config, s.pid
        valor = cfg.opcao(pid, o.chave)
        if o.tipo == "bool":
            v = tk.BooleanVar(value=bool(valor))
            b.check(f, o.rotulo, v, lambda: cfg.set_opcao(pid, o.chave, v.get()), o.dica or None)
            return
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", fill="x", pady=(6, 0))
        ttk.Label(lin, text=o.rotulo + ("" if o.tipo == "texto" and o.linhas > 1 else ":"),
                  style="P.TLabel").pack(side="top" if o.tipo == "texto" else "left", anchor="w")
        if o.tipo == "int":
            v = tk.StringVar(value=str(valor))
            sp = ttk.Spinbox(lin, from_=o.minimo or 0, to=o.maximo or 9999, width=6, textvariable=v,
                             command=lambda: cfg.set_opcao(pid, o.chave, v.get()))
            sp.pack(side="left", padx=(8, 4))
            sp.bind("<FocusOut>", lambda e: (cfg.set_opcao(pid, o.chave, v.get()),
                                             v.set(str(cfg.opcao(pid, o.chave)))))
            if o.unidade:
                ttk.Label(lin, text=o.unidade, style="P.TLabel").pack(side="left")
        elif o.tipo == "escolha":
            nomes = [n for _, n in o.escolhas]
            cb = ttk.Combobox(lin, state="readonly", values=nomes, width=26)
            idx = [k for k, _ in o.escolhas].index(valor) if valor in [k for k, _ in o.escolhas] else 0
            cb.current(idx)
            cb.pack(side="left", padx=(8, 0))
            cb.bind("<<ComboboxSelected>>", lambda e: cfg.set_opcao(pid, o.chave, o.escolhas[cb.current()][0]))
        else:  # texto
            if o.linhas > 1:
                tx = tk.Text(lin, height=o.linhas, width=60, font=("Segoe UI", 10), relief="solid", borderwidth=1)
                tx.insert("1.0", valor or "")
                tx.pack(anchor="w", pady=(4, 0))
                ler = lambda: tx.get("1.0", "end").strip()  # noqa: E731
            else:
                v = tk.StringVar(value=valor or "")
                tx = ttk.Entry(lin, textvariable=v, width=44)
                tx.pack(side="left", padx=(8, 0))
                ler = v.get
            agenda = {}

            def salvar_depois(_e=None):
                if agenda.get("id"):
                    s.f.after_cancel(agenda["id"])
                agenda["id"] = s.f.after(700, lambda: cfg.set_opcao(pid, o.chave, ler()))
            tx.bind("<KeyRelease>", salvar_depois)
            tx.bind("<FocusOut>", lambda e: cfg.set_opcao(pid, o.chave, ler()))
        if o.dica:
            b.dica(f, o.dica)

    def _contas(s):
        """Lista de contas: cada uma com nome, identificação, estado, última sincronização e os próprios
        interruptores. "Adicionar conta" só aparece se o plugin souber conectar contas."""
        f, cfg, pid = s.f, s.comp.config, s.pid
        b.secao(f, "Contas")
        s.caixa_contas = tk.Frame(f, bg=b.CARTAO)
        s.caixa_contas.pack(fill="x")
        s._montar_contas()
        if hasattr(s.plugin, "nova_conta"):
            ttk.Button(f, text="+ Adicionar conta", command=lambda: s.plugin.nova_conta(s.c, s._montar_contas)).pack(
                anchor="w", pady=(6, 0))
        else:
            b.dica(f, "A conexão de contas deste plugin ainda não está disponível.", 0)

    def _montar_contas(s):
        cfg, pid = s.comp.config, s.pid
        for w in s.caixa_contas.winfo_children():
            w.destroy()
        s.selos_contas = {}
        contas = cfg.contas(pid)
        if not contas:
            ttk.Label(s.caixa_contas, text="Nenhuma conta conectada.", style="P.TLabel").pack(anchor="w")
        for c in contas:
            cid = c["id"]
            card = tk.Frame(s.caixa_contas, bg=b.CARTAO, highlightthickness=1, highlightbackground=b.BORDA,
                            padx=10, pady=6)
            card.pack(fill="x", pady=3)
            tk.Label(card, text=f"{c['nome']}  ", bg=b.CARTAO, font=("Segoe UI", 10, "bold")).grid(row=0, column=0,
                                                                                                  sticky="w")
            tk.Label(card, text=c.get("identificacao", ""), bg=b.CARTAO, fg=b.CINZA).grid(row=0, column=1, sticky="w")
            sel = b.selo(card, "", b.CINZA_CLARO)
            sel.grid(row=1, column=0, columnspan=2, sticky="w")
            s.selos_contas[cid] = sel
            va = tk.BooleanVar(value=c.get("ativa", True))
            vn = tk.BooleanVar(value=c.get("notificar", True))
            ttk.Checkbutton(card, text="Ativa", variable=va, style="P.TCheckbutton",
                            command=lambda i=cid, v=va: cfg.set_conta(pid, i, "ativa", v.get())).grid(row=0, column=2)
            ttk.Checkbutton(card, text="Notificar", variable=vn, style="P.TCheckbutton",
                            command=lambda i=cid, v=vn: cfg.set_conta(pid, i, "notificar", v.get())).grid(row=0,
                                                                                                         column=3)
            ttk.Button(card, text="Renomear", command=lambda i=cid: s._renomear(i)).grid(row=1, column=2, pady=(4, 0))
            ttk.Button(card, text="Desconectar", command=lambda i=cid: s._desconectar(i)).grid(row=1, column=3,
                                                                                              pady=(4, 0))
            card.grid_columnconfigure(1, weight=1)

    def _renomear(s, cid):
        from tkinter import simpledialog
        c = s.comp.config.conta(s.pid, cid)
        novo = simpledialog.askstring("Renomear conta", "Nome da conta:", initialvalue=c["nome"], parent=s.c)
        if novo:
            s.comp.config.renomear_conta(s.pid, cid, novo)
            s._montar_contas()

    def _desconectar(s, cid):
        c = s.comp.config.conta(s.pid, cid)
        if messagebox.askyesno("Desconectar conta", f"Desconectar \"{c['nome']}\"?\n\nOs tokens desta conta "
                                                    "serão apagados deste PC.", parent=s.c):
            revogar = getattr(s.plugin, "revogar_conta", None)
            if revogar:
                try:
                    revogar(s.comp, cid)
                except Exception:
                    pass
            s.comp.config.remover_conta(s.pid, cid, s.comp.cofre)
            s._montar_contas()

    def _apagar(s):
        if messagebox.askyesno("Apagar dados do plugin",
                               f"Desligar {s.cls.nome} e apagar todas as configurações, contas e tokens dele?\n\n"
                               "Não dá para desfazer.", parent=s.c):
            s.comp.config.apagar_plugin(s.pid, s.comp.cofre)
            s.c.recriar("plugin", s.pid)

    def atualizar(s):
        g = s.comp.plugins
        est, msg = g.estado(s.pid)
        txt = _rotulo_estado(est, msg)
        if not g.planejado(s.pid) and s.plugin.precisa_thread and est == ct.ATIVO:
            txt += f" · atualizado {b.quando(g.ultima_sync(s.pid))}"
        cor = b.COR_ESTADO.get(est, b.CINZA)
        s.selo.lbl.configure(text=txt, fg=cor if est != ct.DESLIGADO else b.CINZA)
        s.selo.winfo_children()[0].configure(fg=cor)
        if hasattr(s, "v_ativo") and s.v_ativo.get() != s.comp.config.plugin_ativo(s.pid):
            s.v_ativo.set(s.comp.config.plugin_ativo(s.pid))
        for cid, sel in getattr(s, "selos_contas", {}).items():
            e2, m2 = g.estado_de(s.pid, cid)
            sync = g.ultima_sync(s.pid, cid)
            try:
                sel.lbl.configure(text=_rotulo_estado(e2, m2) + f" · última sincronização: {b.quando(sync)}",
                                  fg=b.COR_ESTADO.get(e2, b.CINZA))
                sel.winfo_children()[0].configure(fg=b.COR_ESTADO.get(e2, b.CINZA))
            except tk.TclError:
                pass
