"""Central de notificações: configurações globais, silenciar por serviço e histórico com filtros."""
import datetime
import tkinter as tk
from tkinter import ttk

from companion import contrato as ct

from . import base as b


class PaginaNotificacoes(b.Pagina):
    def construir(s):
        f = s.f
        b.titulo(f, "Notificações", "Avisos que chegam das integrações. Você decide o que aparece e como.")
        if not s.comp:
            return
        cfg = s.comp.config
        g = lambda k: cfg.g(k)  # noqa: E731

        b.secao(f, "Geral")
        s.v = {}
        for chave, rot, dica_txt in (
                ("notificacoes", "Notificações ligadas", "Desligado: nenhuma integração manda avisos."),
                ("animacoes", "O mascote reage (pulinho de alerta nos avisos importantes)", None),
                ("som", "Tocar som nos avisos importantes e críticos", None),
                ("historico", "Guardar histórico", "Só enquanto o app estiver aberto. Some ao fechar.")):
            v = tk.BooleanVar(value=bool(g(chave)))
            s.v[chave] = v
            b.check(f, rot, v, lambda k=chave, vv=v: cfg.set_g(k, vv.get()), dica_txt)

        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(10, 0))
        ttk.Label(lin, text="Mostrar a partir de:", style="P.TLabel").pack(side="left")
        prios = [(ct.CRITICA, "Só críticas"), (ct.IMPORTANTE, "Importantes ou mais"), (ct.NORMAL, "Normais ou mais"),
                 (ct.INFORMATIVA, "Tudo, até as informativas")]
        s.cb_prio = ttk.Combobox(lin, state="readonly", values=[n for _, n in prios], width=26)
        s.cb_prio.current([p for p, _ in prios].index(int(g("prioridade_minima") or 3)))
        s.cb_prio.pack(side="left", padx=(8, 0))
        s.cb_prio.bind("<<ComboboxSelected>>", lambda e: cfg.set_g("prioridade_minima", prios[s.cb_prio.current()][0]))

        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(8, 0))
        ttk.Label(lin, text="Tempo na tela:", style="P.TLabel").pack(side="left")
        s.v_dur = tk.StringVar(value=str(g("duracao")))
        sp = ttk.Spinbox(lin, from_=3, to=30, width=5, textvariable=s.v_dur, command=s._dur)
        sp.pack(side="left", padx=(8, 4))
        sp.bind("<FocusOut>", lambda e: s._dur())
        ttk.Label(lin, text="segundos", style="P.TLabel").pack(side="left")

        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(8, 0))
        ttk.Label(lin, text="Horário silencioso: das", style="P.TLabel").pack(side="left")
        s.v_ini, s.v_fim = tk.StringVar(value=g("silencio_inicio")), tk.StringVar(value=g("silencio_fim"))
        for v, txt in ((s.v_ini, "às"), (s.v_fim, "")):
            e = ttk.Entry(lin, textvariable=v, width=6)
            e.pack(side="left", padx=6)
            e.bind("<FocusOut>", lambda ev: s._silencio())
            e.bind("<Return>", lambda ev: s._silencio())
            if txt:
                ttk.Label(lin, text=txt, style="P.TLabel").pack(side="left")
        s.l_sil = ttk.Label(f, text="Formato HH:MM (ex.: 22:00 às 07:00). Avisos críticos aparecem mesmo assim. "
                                    "Deixe vazio para desligar.", style="Dica.TLabel")
        s.l_sil.pack(anchor="w", padx=(24, 0))

        b.secao(f, "Por serviço")
        b.dica(f, "Desmarque para silenciar um serviço (ele continua funcionando).", 0)
        s.caixa_servicos = tk.Frame(f, bg=b.CARTAO)
        s.caixa_servicos.pack(anchor="w", fill="x")
        s._servicos()

        b.secao(f, "Histórico")
        filtros = ttk.Frame(f, style="P.TFrame")
        filtros.pack(anchor="w", fill="x")
        ttk.Label(filtros, text="Serviço:", style="P.TLabel").pack(side="left")
        s.f_serv = ttk.Combobox(filtros, state="readonly", width=22)
        s.f_serv.pack(side="left", padx=(4, 10))
        ttk.Label(filtros, text="Prioridade:", style="P.TLabel").pack(side="left")
        s.f_prio = ttk.Combobox(filtros, state="readonly", width=14,
                                values=["Todas"] + [ct.NOME_PRIORIDADE[p] for p in sorted(ct.NOME_PRIORIDADE)])
        s.f_prio.current(0)
        s.f_prio.pack(side="left", padx=(4, 10))
        ttk.Button(filtros, text="Marcar todas como lidas",
                   command=lambda: (s.comp.notificacoes.marcar_todas_lidas(), s._hist(forcar=True))).pack(side="left")
        ttk.Button(filtros, text="Limpar", command=lambda: (s.comp.notificacoes.limpar(), s._hist(forcar=True))).pack(
            side="left", padx=(6, 0))
        for cb in (s.f_serv, s.f_prio):
            cb.bind("<<ComboboxSelected>>", lambda e: s._hist(forcar=True))
        cols = ("quando", "servico", "prioridade", "texto")
        s.tv = ttk.Treeview(f, columns=cols, show="headings", height=9)
        for c_, t_, w_ in (("quando", "Quando", 90), ("servico", "Serviço", 130), ("prioridade", "Prioridade", 90),
                           ("texto", "Aviso", 330)):
            s.tv.heading(c_, text=t_)
            s.tv.column(c_, width=w_, anchor="w", stretch=c_ == "texto")
        s.tv.tag_configure("nova", font=("Segoe UI", 9, "bold"))
        s.tv.pack(fill="x", pady=(6, 0))
        s._assinatura = None
        s._hist(forcar=True)

    def _dur(s):
        try:
            v = max(3, min(30, int(s.v_dur.get())))
        except ValueError:
            v = 7
        s.v_dur.set(str(v))
        s.comp.config.set_g("duracao", v)

    def _silencio(s):
        from companion.notificacoes import _hm
        ini, fim = s.v_ini.get().strip(), s.v_fim.get().strip()
        if (ini and _hm(ini) is None) or (fim and _hm(fim) is None):
            s.l_sil.configure(text="Horário inválido: use HH:MM, como 22:00.", foreground=b.VERMELHO)
            return
        s.l_sil.configure(text="Salvo. Avisos críticos aparecem mesmo no horário silencioso.", foreground=b.CINZA)
        s.comp.config.set_g("silencio_inicio", ini)
        s.comp.config.set_g("silencio_fim", fim)

    def _servicos(s):
        cfg = s.comp.config
        for w in s.caixa_servicos.winfo_children():
            w.destroy()
        com_eventos = [(pid, cls) for pid, cls in sorted(s.comp.catalogo.items(), key=lambda kv: kv[1].nome)
                       if cls.eventos and not s.comp.plugins.planejado(pid)]
        for i, (pid, cls) in enumerate(com_eventos):
            v = tk.BooleanVar(value=cfg.plugin_notifica(pid))
            ttk.Checkbutton(s.caixa_servicos, text=f"{cls.icone} {cls.nome}", variable=v, style="P.TCheckbutton",
                            command=lambda p=pid, vv=v: cfg.set_plugin_notifica(p, vv.get())).grid(
                row=i // 2, column=i % 2, sticky="w", padx=(0, 30), pady=2)

    def _hist(s, forcar=False):
        n = s.comp.notificacoes
        nomes = {pid: cls.nome for pid, cls in s.comp.catalogo.items()}
        servicos = sorted({nomes.get(i["plugin"], i["plugin"]) for i in n.historico})
        s.f_serv.configure(values=["Todos"] + servicos)
        if s.f_serv.current() < 0:
            s.f_serv.current(0)
        assin = (len(n.historico), n.nao_lidas(), s.f_serv.get(), s.f_prio.get())
        if assin == s._assinatura and not forcar:
            return
        s._assinatura = assin
        s.tv.delete(*s.tv.get_children())
        serv = s.f_serv.get()
        prio = s.f_prio.get()
        for item in reversed(n.historico):
            nome = nomes.get(item["plugin"], item["plugin"])
            if serv not in ("", "Todos") and nome != serv:
                continue
            if prio not in ("", "Todas") and ct.NOME_PRIORIDADE[item["prioridade"]] != prio:
                continue
            quando = datetime.datetime.fromtimestamp(item["ts"]).strftime("%d/%m %H:%M")
            texto = item["texto"].replace("\n", " · ") + ("" if item["mostrada"] else "  (só no histórico)")
            s.tv.insert("", "end", values=(quando, nome, ct.NOME_PRIORIDADE[item["prioridade"]], texto),
                        tags=() if item["lida"] else ("nova",))
        if not n.historico:
            s.tv.insert("", "end", values=("", "", "", "Nenhuma notificação ainda."))

    def atualizar(s):
        if s.comp:
            s._hist()
