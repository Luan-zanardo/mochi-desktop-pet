"""Privacidade: o que está guardado, onde, e botões para revogar e apagar."""
import os
import tkinter as tk
from tkinter import messagebox, ttk

from . import base as b


class Privacidade(b.Pagina):
    def construir(s):
        f = s.f
        b.titulo(f, "Privacidade", "O que fica guardado neste PC e como apagar.")
        b.secao(f, "Como seus dados são tratados")
        for t in ("O mascote nunca lê o que você digita nem o que você copia: só percebe que algo aconteceu.",
                  "Tokens e senhas de serviços ficam criptografados com a proteção do Windows (DPAPI): só o seu "
                  "usuário, neste PC, consegue abrir. Eles nunca vão para o bitu_config.json nem para o log.",
                  "Nada das integrações (e-mails, Jira, música, notificações) vai para a rede dos amigos.",
                  "O histórico de notificações fica só na memória e some quando o app fecha.",
                  "Plugins só vêm de dentro do app. Não existe instalação de código de terceiros."):
            ttk.Label(f, text=f"•  {t}", style="P.TLabel", wraplength=600, justify="left").pack(anchor="w", pady=1)

        b.secao(f, "Guardado no cofre criptografado")
        s.l_cofre = ttk.Label(f, text="", style="P.TLabel", justify="left", wraplength=600)
        s.l_cofre.pack(anchor="w")
        b.secao(f, "Outros dados")
        s.l_outros = ttk.Label(f, text="", style="P.TLabel", justify="left", wraplength=600)
        s.l_outros.pack(anchor="w")

        b.secao(f, "Revogar acessos")
        b.dica(f, "Desconecta e apaga tudo de um plugin (configurações, contas e tokens).", 0)
        s.caixa = tk.Frame(f, bg=b.CARTAO)
        s.caixa.pack(anchor="w", fill="x", pady=(4, 0))
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(12, 0))
        ttk.Button(lin, text="Apagar histórico de notificações", command=s._limpar_hist).pack(side="left", padx=(0, 6))
        ttk.Button(lin, text="Desconectar e apagar tudo das integrações...", command=s._tudo).pack(side="left")
        s._assin = None

    def _limpar_hist(s):
        if s.comp:
            s.comp.notificacoes.limpar()

    def _tudo(s):
        if not s.comp:
            return
        if messagebox.askyesno("Apagar tudo das integrações",
                               "Desligar todos os plugins, desconectar todas as contas e apagar todos os tokens "
                               "guardados?\n\nO mascote, a aparência e o Jira antigo não são afetados.\n"
                               "Não dá para desfazer.", parent=s.c):
            for pid in list(s.comp.catalogo):
                if pid != "jira":
                    s.comp.config.apagar_plugin(pid, s.comp.cofre)
            s.comp.notificacoes.limpar()
            s._assin = None

    def _revogar(s, pid):
        cls = s.comp.catalogo[pid]
        if messagebox.askyesno("Revogar acesso", f"Desligar {cls.nome} e apagar tudo dele?", parent=s.c):
            if pid == "jira":
                s.pet.jira_desconectar_tudo()
            s.comp.config.apagar_plugin(pid, s.comp.cofre)
            s._assin = None

    def atualizar(s):
        if not s.comp:
            return
        chaves = s.comp.cofre.chaves()
        nomes = {pid: cls.nome for pid, cls in s.comp.catalogo.items()}
        por_plugin = {}
        for k in chaves:
            por_plugin.setdefault(k.split(":", 1)[0], 0)
            por_plugin[k.split(":", 1)[0]] += 1
        txt = "\n".join(f"{nomes.get(p, p)}: {n} item(ns)" for p, n in sorted(por_plugin.items())) or "Nada guardado."
        s.l_cofre.configure(text=txt + f"\nArquivo: {os.path.basename(s.comp.cofre.arquivo)} (só nomes são mostrados "
                                       "aqui, nunca os valores)")
        try:
            import jira_bitu as jb
            jira = "guardado" if jb.ler_token() else "nenhum"
        except Exception:
            jira = "?"
        s.l_outros.configure(text=f"Token do Jira (Gerenciador de Credenciais do Windows): {jira}\n"
                                  f"Notificações no histórico: {len(s.comp.notificacoes.historico)}\n"
                                  "Configurações (sem segredos): bitu_config.json")
        com_dados = [p for p in sorted(s.comp.catalogo, key=lambda x: nomes[x])
                     if not s.comp.plugins.planejado(p)
                     and (p in s.comp.config.dados["plugins"] or s.comp.config.contas(p) or p in por_plugin
                          or (p == "jira" and jira == "guardado"))]
        assin = tuple(com_dados)
        if assin == s._assin:
            return
        s._assin = assin
        for w in s.caixa.winfo_children():
            w.destroy()
        if not com_dados:
            ttk.Label(s.caixa, text="Nenhuma integração com dados guardados.", style="P.TLabel").pack(anchor="w")
        for p in com_dados:
            lin = tk.Frame(s.caixa, bg=b.CARTAO)
            lin.pack(fill="x", pady=1)
            tk.Label(lin, text=f"{s.comp.catalogo[p].icone}  {nomes[p]}", bg=b.CARTAO, width=30, anchor="w").pack(
                side="left")
            ttk.Button(lin, text="Revogar e apagar", command=lambda x=p: s._revogar(x)).pack(side="left")
