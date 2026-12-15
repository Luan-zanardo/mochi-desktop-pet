"""Página inicial: resumo do mascote, das integrações e dos últimos avisos."""
import datetime
import tkinter as tk
from tkinter import ttk

from companion import contrato as ct

from . import base as b


class Inicio(b.Pagina):
    def construir(s):
        f = s.f
        b.titulo(f, f"Olá! Aqui é a central do {s.pet.nome}.",
                 "Tudo do mascote num lugar só: integrações, notificações e configurações.")
        s.cards = tk.Frame(f, bg=b.CARTAO)
        s.cards.pack(fill="x", pady=(10, 0))
        s.vals = {}
        for i, (chave, rot, destino) in enumerate((("plugins", "Integrações ligadas", "plugins"),
                                                    ("avisos", "Avisos não lidos", "notificacoes"),
                                                    ("erros", "Com erro", "plugins"))):
            c = tk.Frame(s.cards, bg=b.LILAS, padx=16, pady=12, cursor="hand2")
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            v = tk.Label(c, text="–", bg=b.LILAS, fg=b.ROXO_ESCURO, font=("Segoe UI", 22, "bold"))
            v.pack(anchor="w")
            tk.Label(c, text=rot, bg=b.LILAS, fg=b.CINZA, font=("Segoe UI", 9)).pack(anchor="w")
            for w in (c, v) + tuple(c.winfo_children()):
                w.bind("<Button-1>", lambda e, d=destino: s.c.ir(d))
            s.vals[chave] = v
            s.cards.grid_columnconfigure(i, weight=1)

        b.secao(f, "Integrações ligadas")
        s.caixa = tk.Frame(f, bg=b.CARTAO)
        s.caixa.pack(fill="x")
        b.secao(f, "Últimos avisos")
        s.ult = ttk.Label(f, text="", style="P.TLabel", justify="left", wraplength=600)
        s.ult.pack(anchor="w")
        b.secao(f, "Atalhos")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w")
        ttk.Button(lin, text="🧩 Ver todos os plugins", command=lambda: s.c.ir("plugins")).pack(side="left", padx=(0, 6))
        ttk.Button(lin, text="🎨 Editar aparência", command=s.pet.abrir_editor).pack(side="left", padx=(0, 6))
        ttk.Button(lin, text="🔒 Privacidade", command=lambda: s.c.ir("privacidade")).pack(side="left")
        s._assin = None

    def atualizar(s):
        if not s.comp:
            s.vals["plugins"].configure(text="0")
            return
        g, cfg, n = s.comp.plugins, s.comp.config, s.comp.notificacoes
        ligados = [p for p in sorted(s.comp.catalogo, key=lambda p: s.comp.catalogo[p].nome)
                   if not g.planejado(p) and cfg.plugin_ativo(p) and cfg.g("ligado")]
        estados = {p: g.estado(p) for p in ligados}
        s.vals["plugins"].configure(text=str(len(ligados)))
        s.vals["avisos"].configure(text=str(n.nao_lidas()))
        erros = sum(1 for e, _ in estados.values() if e == ct.ERRO)
        s.vals["erros"].configure(text=str(erros), fg=b.VERMELHO if erros else b.ROXO_ESCURO)
        assin = tuple((p, estados[p]) for p in ligados)
        if assin != s._assin:
            s._assin = assin
            for w in s.caixa.winfo_children():
                w.destroy()
            if not ligados:
                ttk.Label(s.caixa, text="Nenhuma integração ligada." if cfg.g("ligado") else
                          "Todas as integrações estão desligadas (Plugins → Integrações ligadas).",
                          style="P.TLabel").pack(anchor="w")
            for p in ligados:
                est, msg = estados[p]
                cls = s.comp.catalogo[p]
                lin = tk.Frame(s.caixa, bg=b.CARTAO, cursor="hand2")
                lin.pack(fill="x", pady=1)
                tk.Label(lin, text=f"{cls.icone}  {cls.nome}", bg=b.CARTAO, font=("Segoe UI", 10), width=26,
                         anchor="w").pack(side="left")
                msg = msg if len(msg) <= 60 else msg[:57] + "..."
                sel = b.selo(lin, ct.NOME_ESTADO.get(est, est) + (f" · {msg}" if msg else ""), b.COR_ESTADO.get(est))
                sel.pack(side="left")
                for w in (lin,) + tuple(lin.winfo_children()):
                    w.bind("<Button-1>", lambda e, x=p: s.c.ir("plugin", x))
        ult = n.historico[-5:]
        nomes = {pid: cls.nome for pid, cls in s.comp.catalogo.items()}
        txt = "\n".join(f"{datetime.datetime.fromtimestamp(i['ts']):%H:%M}  ·  {nomes.get(i['plugin'], i['plugin'])}"
                        f"  ·  {i['texto'].splitlines()[0]}" for i in reversed(ult))
        s.ult.configure(text=txt or "Nenhum aviso ainda.")
